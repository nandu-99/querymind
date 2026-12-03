from hmac import compare_digest, digest
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, StringConstraints

from .chat.store import ChatSession, ChatStore

SESSION_COOKIE = "querymind_session"
OWNER_COOKIE = "querymind_owner"
SESSION_SECONDS = 7 * 24 * 60 * 60


class SessionStart(BaseModel):
    pass


class OwnerLogin(BaseModel):
    token: Annotated[str, StringConstraints(min_length=1, max_length=512)]


class SessionAccess:
    def __init__(self, store: ChatStore, *, owner_token: str = "", secure: bool = False):
        self.store = store
        self.owner_token = owner_token.encode()
        self.secure = secure
        if owner_token and not 32 <= len(owner_token) <= 512:
            raise ValueError("QUERYMIND_OWNER_TOKEN must contain between 32 and 512 characters.")

    def current(self, request: Request) -> ChatSession | None:
        try:
            session_id = UUID(request.cookies.get(SESSION_COOKIE, ""))
        except ValueError:
            return None
        if not self.store.active_session(session_id):
            return None
        proof = request.cookies.get(OWNER_COOKIE, "").encode()
        is_owner = bool(self.owner_token) and compare_digest(proof, self.owner_proof(session_id).encode())
        return ChatSession(session_id, is_owner)

    def require_session(self, request: Request, response: Response) -> ChatSession:
        session = self.current(request)
        if session is None:
            raise HTTPException(status_code=401, detail="Start a session or refresh the page to continue.")
        response.headers["Cache-Control"] = "private, no-store"
        return session

    def require_owner(self, request: Request, response: Response) -> None:
        session = self.current(request)
        if session is None or not session.is_owner:
            raise HTTPException(status_code=403, detail="Owner access is required to edit business definitions.")
        response.headers["Cache-Control"] = "private, no-store"

    def owner_proof(self, session_id: UUID) -> str:
        return digest(self.owner_token, b"querymind-owner:" + session_id.bytes, "sha256").hex()

    def set_cookie(self, request: Request, response: Response, name: str, value: str) -> None:
        response.set_cookie(
            name, value, max_age=SESSION_SECONDS, httponly=True,
            secure=self.secure or request.url.scheme == "https", samesite="strict",
        )

    def router(self) -> APIRouter:
        router = APIRouter(prefix="/api/session")

        @router.post("")
        def start_session(body: SessionStart, request: Request, response: Response) -> dict[str, bool]:
            session = self.current(request)
            if session is None:
                session = ChatSession(self.store.create_session(SESSION_SECONDS), False)
                self.set_cookie(request, response, SESSION_COOKIE, str(session.id))
            response.headers["Cache-Control"] = "private, no-store"
            return {"is_owner": session.is_owner, "owner_access_enabled": bool(self.owner_token)}

        @router.post("/owner")
        def sign_in(body: OwnerLogin, request: Request, response: Response) -> dict[str, bool]:
            if not self.owner_token or not compare_digest(body.token.encode(), self.owner_token):
                raise HTTPException(status_code=403, detail="The owner token is invalid or owner access is disabled.")
            session = self.require_session(request, response)
            self.set_cookie(request, response, OWNER_COOKIE, self.owner_proof(session.id))
            return {"is_owner": True, "owner_access_enabled": True}

        return router
