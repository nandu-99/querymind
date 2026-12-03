import re
import unicodedata
from typing import Annotated
from uuid import uuid4

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field, StringConstraints, field_validator

from .catalog import TABLES
from .chat.store import ChatStore
from .sessions import SessionAccess

COLUMNS = "id, name, meaning, calculation, grain, reporting_date, related_tables, version"
METRIC_ID_PATTERN = r"^[a-z0-9_]{1,80}$"
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class DefinitionInput(BaseModel):
    name: Name
    meaning: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    calculation: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    grain: ShortText
    reporting_date: ShortText
    related_tables: list[str] = Field(min_length=1, max_length=len(TABLES))

    @field_validator("name", "meaning", "calculation", "grain", "reporting_date")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if "\0" in value:
            raise ValueError("Definition text cannot contain a null character.")
        return value

    @field_validator("related_tables")
    @classmethod
    def validate_tables(cls, tables: list[str]) -> list[str]:
        if not set(tables) <= TABLES.keys() or len(set(tables)) != len(tables):
            raise ValueError("Choose distinct marketplace tables.")
        return tables


class DefinitionEdit(DefinitionInput):
    version: int = Field(ge=1)


class BusinessDefinition(DefinitionEdit):
    id: str


def list_business_definitions(store: ChatStore) -> list[dict]:
    with store.connect() as connection:
        return connection.execute(f"SELECT {COLUMNS} FROM chat.business_definitions ORDER BY lower(name), id").fetchall()


def get_business_definition(store: ChatStore, definition_id: str) -> BusinessDefinition | None:
    with store.connect() as connection:
        row = connection.execute(
            f"SELECT {COLUMNS} FROM chat.business_definitions WHERE id = %s", (definition_id,),
        ).fetchone()
    return BusinessDefinition.model_validate(row) if row is not None else None


def business_definitions_router(store: ChatStore, access: SessionAccess) -> APIRouter:
    router = APIRouter(prefix="/api/business-definitions")
    owner_required = [Depends(access.require_owner)]

    @router.get("")
    def list_definitions() -> list[BusinessDefinition]:
        try:
            return list_business_definitions(store)
        except psycopg.Error as error:
            raise glossary_error(error) from error

    @router.post("", status_code=201, dependencies=owner_required)
    def create_definition(definition: DefinitionInput) -> BusinessDefinition:
        slug = unicodedata.normalize("NFKD", definition.name).encode("ascii", "ignore").decode().lower()
        slug = re.sub(r"[^a-z0-9]+", "_", slug).strip("_")[:45].rstrip("_")
        definition_id = f"{slug}_{uuid4().hex}" if slug else uuid4().hex
        try:
            with store.connect() as connection:
                return connection.execute(f"""
                    INSERT INTO chat.business_definitions
                        (id, name, meaning, calculation, grain, reporting_date, related_tables)
                    VALUES (%(id)s, %(name)s, %(meaning)s, %(calculation)s, %(grain)s, %(reporting_date)s, %(related_tables)s)
                    RETURNING {COLUMNS}
                    """, {**definition.model_dump(), "id": definition_id}).fetchone()
        except psycopg.Error as error:
            raise glossary_error(error) from error

    @router.put("/{definition_id}", dependencies=owner_required)
    def update_definition(
        definition_id: Annotated[str, Path(pattern=METRIC_ID_PATTERN)], definition: DefinitionEdit,
    ) -> BusinessDefinition:
        try:
            with store.connect() as connection:
                saved = connection.execute(f"""
                    UPDATE chat.business_definitions
                    SET name = %(name)s, meaning = %(meaning)s, calculation = %(calculation)s,
                        grain = %(grain)s, reporting_date = %(reporting_date)s, related_tables = %(related_tables)s,
                        version = version + 1
                    WHERE id = %(id)s AND version = %(version)s
                    RETURNING {COLUMNS}
                    """, {**definition.model_dump(), "id": definition_id}).fetchone()
                if saved is not None:
                    return saved
                existing = connection.execute(
                    "SELECT 1 FROM chat.business_definitions WHERE id = %s", (definition_id,),
                ).fetchone()
                if existing:
                    raise HTTPException(status_code=409, detail="This definition has changed. Reload it before editing again.")
                raise HTTPException(status_code=404, detail="Business definition not found.")
        except psycopg.Error as error:
            raise glossary_error(error) from error

    return router


def glossary_error(error: psycopg.Error) -> HTTPException:
    if isinstance(error, psycopg.errors.UniqueViolation):
        return HTTPException(status_code=409, detail="A business definition with that name already exists.")
    if isinstance(error, psycopg.errors.UndefinedTable):
        return HTTPException(status_code=503, detail="Apply migration 005_business_definitions.sql to the chat database.")
    return HTTPException(status_code=503, detail="The business definitions are unavailable.")
