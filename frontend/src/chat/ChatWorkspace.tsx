import { IconArrowRight, IconArrowUp } from "@tabler/icons-react"
import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react"
import { useNavigate } from "react-router-dom"
import { getSchema } from "../schema/api"
import { createChat, getChat, statusAfter, submitTurn, subscribeToTurn, type Turn } from "./api"
import { TurnView } from "./TurnView"

const returnsPrompt = "Which delivery city had the highest order return rate for March 2026?"
const breakdownPrompt = "Which product categories contributed the most returned units there?"
const chartPrompt = "Show that as a bar chart."
const prompts = [
  "How much did customers pay for orders containing electronics, by delivery city?",
  "How many orders were delivered in each city?",
]

function returnsFollowups(turn?: Turn) {
  const event = turn?.events.at(-1)
  if (event?.kind === "clarification" && event.data.return_investigation?.awaiting_city) {
    return event.data.return_investigation.cities
  }
  if (event?.kind !== "answer_ready" || !event.data.return_investigation?.cities.length) return []
  return event.data.result.columns.includes("city") ? [breakdownPrompt] : [chartPrompt]
}

export function ChatWorkspace({ chatId, onSubmitted }: { chatId?: string; onSubmitted: () => void }) {
  const navigate = useNavigate()
  const [turns, setTurns] = useState<Turn[]>([])
  const [returnsAvailable, setReturnsAvailable] = useState(false)
  const [draft, setDraft] = useState("")
  const [loadState, setLoadState] = useState(chatId ? "loading" : "ready")
  const [loadAttempt, setLoadAttempt] = useState(0)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState("")
  const [connection, setConnection] = useState<"connected" | "reconnecting" | "closed">("connected")
  const inFlight = useRef(false)
  const mounted = useRef(false)
  const submission = useRef<{ question: string; key: string; chatId?: string } | null>(null)
  const timeline = useRef<HTMLDivElement>(null)
  const composer = useRef<HTMLTextAreaElement>(null)
  const nearBottom = useRef(true)
  const active = turns.find((turn) => turn.status === "queued" || turn.status === "running")
  const activeId = active?.id
  const cursor = useRef(0)
  cursor.current = active?.events.at(-1)?.sequence ?? 0

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])

  useEffect(() => {
    if (!chatId) return
    const controller = new AbortController()
    getChat(chatId, controller.signal).then((chat) => {
      setTurns(chat.turns)
      setLoadState("ready")
    }).catch(() => {
      if (!controller.signal.aborted) setLoadState("failed")
    })
    return () => controller.abort()
  }, [chatId, loadAttempt])

  useEffect(() => {
    if (!activeId || loadState !== "ready") return
    return subscribeToTurn(activeId, cursor.current, (event) => {
      setTurns((current) => current.map((turn) => {
        if (turn.id !== activeId || event.sequence <= (turn.events.at(-1)?.sequence ?? 0)) return turn
        return { ...turn, status: statusAfter(event), events: [...turn.events, event] }
      }))
    }, setConnection)
  }, [activeId, loadState])

  useEffect(() => {
    const element = timeline.current
    if (element && nearBottom.current) element.scrollTop = element.scrollHeight
  }, [turns, loadState])

  async function send(question: string) {
    const clean = question.trim()
    if (!clean || inFlight.current || activeId || loadState !== "ready") return
    inFlight.current = true
    setSending(true)
    setError("")
    setConnection("connected")
    nearBottom.current = true
    const request = submission.current?.question === clean
      ? submission.current
      : { question: clean, key: crypto.randomUUID(), chatId: chatId ?? submission.current?.chatId }
    submission.current = request
    try {
      request.chatId ??= (await createChat()).id
      const { turn_id } = await submitTurn(request.chatId, clean, request.key)
      submission.current = null
      onSubmitted()
      if (!mounted.current) return
      setDraft("")
      if (request.chatId !== chatId) {
        navigate(`/chat/${request.chatId}`)
      } else {
        setTurns((current) => current.some((turn) => turn.id === turn_id)
          ? current
          : [...current, { id: turn_id, question: clean, events: [], status: "queued" }])
      }
    } catch (cause) {
      setDraft(clean)
      setError(cause instanceof Error ? cause.message : "Could not send this message.")
    } finally {
      inFlight.current = false
      setSending(false)
    }
  }

  const disabled = sending || Boolean(activeId) || loadState !== "ready"

  function submit(event: FormEvent) {
    event.preventDefault()
    void send(draft)
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      void send(draft)
    }
  }

  function reloadChat() {
    setLoadState("loading")
    setLoadAttempt((attempt) => attempt + 1)
  }

  const empty = loadState === "ready" && turns.length === 0
  const followups = returnsFollowups(turns.at(-1))

  useEffect(() => {
    if (!empty) return
    const controller = new AbortController()
    getSchema(controller.signal).then(({ tables }) => {
      if (controller.signal.aborted) return
      const names = new Set(tables.map(({ name }) => name))
      setReturnsAvailable(names.has("returns") && names.has("return_items"))
    }).catch(() => {})
    return () => controller.abort()
  }, [empty])

  function choosePrompt(prompt: string) {
    setDraft(prompt)
    composer.current?.focus()
  }

  return (
    <main className="grid min-h-0 flex-1 grid-rows-[minmax(0,1fr)_auto] overflow-clip">
      <div
        ref={timeline}
        role="region"
        aria-label="Chat messages"
        tabIndex={0}
        className="min-h-0 overflow-y-auto overscroll-y-contain focus-visible:-outline-offset-2"
        onScroll={(event) => {
          const el = event.currentTarget
          nearBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 96
        }}
      >
        {empty ? (
          <section className="mx-auto flex min-h-full w-full max-w-[46rem] flex-col justify-center px-4 py-10 sm:px-7">
            <h1 className="text-[clamp(1.9rem,5vw,2.8rem)] leading-[1.1] font-semibold tracking-[-0.045em]">
              What would you like to know about your store?
            </h1>
            <div className="mt-8 max-w-[36rem] border-t border-edge">
              {(returnsAvailable ? [returnsPrompt, ...prompts] : prompts).map((prompt) => (
                <button
                  key={prompt}
                  disabled={sending}
                  onClick={() => choosePrompt(prompt)}
                  className="flex w-full items-center justify-between gap-4 border-b border-edge py-3 text-left text-sm text-muted hover:text-ink disabled:opacity-50"
                >
                  <span>{prompt}</span>
                  <IconArrowRight size={16} stroke={1.5} className="shrink-0" />
                </button>
              ))}
            </div>
          </section>
        ) : (
          <div className="mx-auto w-full max-w-[46rem] space-y-9 px-4 pt-8 pb-6 sm:px-7 sm:pt-10">
            {loadState === "loading" && <p role="status" className="text-sm text-muted">Loading conversation…</p>}
            {loadState === "failed" && (
              <p role="alert" className="text-sm text-error">
                Could not load this conversation. <button onClick={reloadChat} className="underline">Try again</button>
              </p>
            )}
            {loadState === "ready" && turns.map((turn) => <TurnView key={turn.id} turn={turn} />)}
            {!disabled && followups.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {followups.map((prompt) => <button key={prompt} onClick={() => choosePrompt(prompt)}
                  className="rounded-md border border-edge bg-white px-3 py-2 text-left text-sm hover:bg-selected">
                  {prompt}
                </button>)}
              </div>
            )}
            {loadState === "ready" && activeId && connection === "reconnecting" && (
              <p role="status" className="text-sm text-muted">Reconnecting to the query…</p>
            )}
            {loadState === "ready" && activeId && connection === "closed" && (
              <p role="alert" className="text-sm text-error">
                The progress connection closed. <button onClick={reloadChat} className="underline">Restore progress</button>
              </p>
            )}
          </div>
        )}
      </div>
      <div className="bg-paper px-4 pt-2 pb-5 sm:px-7 sm:pb-7">
        <form onSubmit={submit} className="mx-auto w-full max-w-[42.5rem]">
          {error && <p role="alert" className="mb-2 text-sm text-error">{error}</p>}
          <div className="flex items-end gap-2 rounded-xl border border-edge bg-white p-2 focus-within:border-muted">
            <textarea
              ref={composer}
              aria-label="Ask about your store"
              placeholder="Ask about your store…"
              value={draft}
              rows={1}
              maxLength={4000}
              onChange={(event) => setDraft(event.currentTarget.value)}
              onKeyDown={onKeyDown}
              className="min-h-9 max-h-32 flex-1 resize-none rounded-md px-2 py-2 text-[15px] leading-5 placeholder:text-muted focus-visible:outline-none [field-sizing:content]"
            />
            <button
              type="submit"
              aria-label="Send message"
              disabled={disabled || !draft.trim()}
              className="grid size-9 shrink-0 place-items-center rounded-[8px] bg-action text-white transition-colors hover:bg-ink disabled:bg-selected disabled:text-muted"
            >
              <IconArrowUp size={19} stroke={1.65} />
            </button>
          </div>
        </form>
      </div>
    </main>
  )
}
