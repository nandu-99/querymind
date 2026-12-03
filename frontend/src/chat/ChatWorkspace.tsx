import { IconArrowRight, IconArrowUp, IconChartBar, IconPackage, IconWallet } from "@tabler/icons-react"
import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react"
import { useNavigate } from "react-router-dom"
import { getSchema } from "../schema/api"
import { BrandMark } from "../layout/Brand"
import { createChat, getChat, statusAfter, submitTurn, subscribeToTurn, type Turn } from "./api"
import { TurnView } from "./TurnView"

const returnsPrompt = "Which delivery city had the highest order return rate for March 2026?"
const breakdownPrompt = "Which product categories contributed the most returned units there?"
const chartPrompt = "Show that as a bar chart."
const prompts = [
  { label: "Electronics payments", question: "How much did customers pay for orders containing electronics, by delivery city?", icon: IconWallet },
  { label: "Delivered orders", question: "How many orders were delivered in each city?", icon: IconPackage },
]

function suggestedFollowups(turn?: Turn) {
  const event = turn?.events.at(-1)
  if (event?.kind === "clarification" && event.data.return_investigation?.awaiting_city) {
    return event.data.return_investigation.cities
  }
  if (event?.kind !== "answer_ready" || !event.data.result.rows.length) return []
  return event.data.return_investigation?.cities.length && event.data.result.columns.includes("city")
    ? [breakdownPrompt] : [chartPrompt]
}

export function ChatWorkspace({ chatId, initialQuestion, onSubmitted }: {
  chatId?: string
  initialQuestion: string
  onSubmitted: () => void
}) {
  const navigate = useNavigate()
  const [turns, setTurns] = useState<Turn[]>([])
  const [returnsAvailable, setReturnsAvailable] = useState(false)
  const [draft, setDraft] = useState(initialQuestion)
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
  const followups = suggestedFollowups(turns.at(-1))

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
    <main className="relative isolate grid min-h-0 flex-1 grid-rows-[minmax(0,1fr)_auto] overflow-clip">
      <div aria-hidden="true" className="workspace-chat-light pointer-events-none absolute inset-x-0 top-0 -z-10 h-[min(48%,360px)]" />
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
          <section className="mx-auto flex min-h-full w-full max-w-[51rem] flex-col justify-center px-4 py-9 sm:px-7 sm:py-12">
            <div className="grid size-11 place-items-center rounded-[13px] border border-[#dcd7e5] bg-linear-to-br from-white to-accent-soft text-accent shadow-[0_4px_12px_#6445a212]"><BrandMark className="size-6" /></div>
            <h1 className="mt-5 max-w-xl text-[clamp(34px,4vw,56px)] leading-[1.04] font-[520] tracking-[-.065em]">
              What would you like to know about your store?
            </h1>
            <p className="mt-4 max-w-[47ch] text-base leading-relaxed text-muted">Start with a question about orders or payments in the sample marketplace.</p>
            <div className="mt-7 overflow-hidden rounded-2xl border border-edge bg-white/85 shadow-[0_5px_18px_#33264509]">
              {[...prompts, {
                label: returnsAvailable ? "Investigate returns" : "Compare cities",
                question: returnsAvailable ? returnsPrompt : "Which delivery city performed best?",
                icon: IconChartBar,
              }].map(({ question, label, icon: Icon }) => (
                <button
                  key={question}
                  disabled={sending}
                  onClick={() => choosePrompt(question)}
                  className="flex w-full items-center gap-3 px-3 py-2.5 text-left not-last:border-b not-last:border-edge hover:bg-panel focus-visible:outline-inset disabled:opacity-50 sm:px-4"
                >
                  <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-accent-soft text-accent"><Icon size={16} aria-hidden="true" /></span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-semibold">{label}</span>
                    <span className="mt-0.5 block text-xs leading-snug text-muted">{question}</span>
                  </span>
                  <IconArrowRight size={16} stroke={1.5} className="shrink-0 text-muted" aria-hidden="true" />
                </button>
              ))}
            </div>
          </section>
        ) : (
          <div className="mx-auto w-full max-w-[51rem] space-y-7 px-4 py-6 sm:space-y-8 sm:px-7 sm:py-8">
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
                  className="rounded-lg border border-edge bg-white px-3 py-2 text-left text-sm hover:bg-accent-soft">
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
      <div className="bg-linear-to-t from-paper via-paper to-paper/70 pt-2 pb-[max(16px,env(safe-area-inset-bottom))] sm:pb-6">
        <form onSubmit={submit} className="mx-auto w-full max-w-[51rem] px-4 sm:px-7">
          {error && <p role="alert" className="mb-2 text-sm text-error">{error}</p>}
          <div className="flex items-end gap-2 rounded-2xl border border-edge bg-white p-2 shadow-[0_5px_24px_#33264512] focus-within:border-accent/55">
            <textarea
              ref={composer}
              aria-label="Ask about your store"
              placeholder="Ask about your store…"
              value={draft}
              rows={1}
              maxLength={4000}
              onChange={(event) => setDraft(event.currentTarget.value)}
              onKeyDown={onKeyDown}
              className="min-h-10 max-h-32 min-w-0 flex-1 resize-none rounded-md px-2 py-2.5 text-base leading-5 placeholder:text-muted focus-visible:outline-none [field-sizing:content] sm:text-[15px]"
            />
            <button
              type="submit"
              aria-label="Send message"
              disabled={disabled || !draft.trim()}
              className="brand-action grid size-10 shrink-0 place-items-center rounded-xl disabled:border-edge disabled:bg-panel disabled:bg-none disabled:text-subtle disabled:shadow-none"
            >
              <IconArrowUp size={19} stroke={1.65} />
            </button>
          </div>
        </form>
      </div>
    </main>
  )
}
