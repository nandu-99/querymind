export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = typeof body?.detail === "string" ? body.detail : null
    throw new Error(detail ?? `QueryMind could not complete the request (${response.status}).`)
  }
  return response.status === 204 ? undefined as T : response.json()
}
