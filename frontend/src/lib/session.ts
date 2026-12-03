import { request } from "./api"

type Session = { is_owner: boolean; owner_access_enabled: boolean }

let pendingSession: Promise<Session> | undefined

export function ensureSession(): Promise<Session> {
  if (!pendingSession) {
    pendingSession = startSession().finally(() => { pendingSession = undefined })
  }
  return pendingSession
}

function startSession() {
  return request<Session>("/api/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: "{}",
  })
}

export async function signInAsOwner(token: string) {
  await ensureSession()
  return request<Session>("/api/session/owner", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  })
}
