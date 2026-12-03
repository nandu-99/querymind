import { request } from "../lib/api"
import { ensureSession } from "../lib/session"
import type { BusinessDefinition } from "../schema/definitionsApi"

export type Scalar = string | number | boolean | null
export type Result = { columns: string[]; rows: Scalar[][]; truncated: boolean }
export type Chart = { kind: "bar" | "line"; label_index: number; series: number[]; result: Result }
export type QueryTrace = {
  sql: string
  attempt: number
  metric: BusinessDefinition | null
  tables: string[]
  clauses: { scope: string; kind: string; sql: string; date: boolean }[]
}
export type TurnPerformance = {
  turn_ms: number
  glossary_lookup_ms: number
  sql_generation_ms: number
  analytics_database_ms: number
  model_requests: number
  analytics_queries: number
  prompt_tokens: number
  completion_tokens: number
}

type EventPayloads = {
  metric_selected: { id: string; name: string; version: number }
  sql_generated: { sql: string; attempt: number }
  validating: { attempt: number }
  running: { attempt: number }
  repairing: { attempt: number; message: string }
  answer_ready: { answer: string; duration_ms: number; result: Result; trace?: QueryTrace; performance?: TurnPerformance;
    return_investigation?: { cities: string[] } }
  chart_ready: { chart: Chart; performance?: TurnPerformance }
  clarification: { message: string; return_investigation?: { cities: string[]; awaiting_city: boolean } }
  error: { message: string; status_code?: number }
}

type EventKind = keyof EventPayloads
export type TurnEvent = {
  [Kind in EventKind]: { sequence: number; kind: Kind; data: EventPayloads[Kind] }
}[EventKind]
export type TurnStatus = "queued" | "running" | "completed" | "clarification" | "failed"
export type Turn = { id: string; question: string; status: TurnStatus; events: TurnEvent[] }
export type Chat = { id: string; title: string; created_at: string; updated_at: string }
export type Conversation = Chat & { turns: Turn[] }

export const listChats = async (signal?: AbortSignal) => {
  await ensureSession()
  return request<Chat[]>("/api/chats", { signal })
}
export const createChat = async () => {
  await ensureSession()
  return request<Chat>("/api/chats", { method: "POST" })
}
export const getChat = async (chatId: string, signal?: AbortSignal) => {
  await ensureSession()
  return request<Conversation>(`/api/chats/${chatId}`, { signal })
}
export const deleteChat = (chatId: string) =>
  request<void>(`/api/chats/${chatId}`, { method: "DELETE" })
export const submitTurn = (chatId: string, question: string, key: string) =>
  request<{ turn_id: string }>(`/api/chats/${chatId}/turns`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Idempotency-Key": key },
    body: JSON.stringify({ question }),
  })

export function statusAfter(event: TurnEvent): TurnStatus {
  switch (event.kind) {
    case "answer_ready":
    case "chart_ready":
      return "completed"
    case "clarification":
      return "clarification"
    case "error":
      return "failed"
    default:
      return "running"
  }
}

export function subscribeToTurn(
  turnId: string,
  after: number,
  onEvent: (event: TurnEvent) => void,
  onConnection: (state: "connected" | "reconnecting" | "closed") => void,
) {
  const source = new EventSource(`/api/turns/${turnId}/events?after=${after}`)
  const events: EventKind[] = [
    "metric_selected", "sql_generated", "validating", "running", "repairing", "answer_ready", "chart_ready", "clarification", "error",
  ]
  source.onopen = () => onConnection("connected")
  source.onerror = (event) => {
    if (!(event instanceof MessageEvent)) {
      onConnection(source.readyState === EventSource.CLOSED ? "closed" : "reconnecting")
    }
  }

  for (const kind of events) {
    source.addEventListener(kind, (message) => {
      if (!(message instanceof MessageEvent)) return
      const event = { kind, sequence: Number(message.lastEventId), data: JSON.parse(message.data) } as TurnEvent
      onEvent(event)
      if (statusAfter(event) !== "running") {
        source.close()
        onConnection("connected")
      }
    })
  }
  return () => source.close()
}
