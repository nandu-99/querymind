import * as Collapsible from "@radix-ui/react-collapsible"
import {
  IconArrowRight, IconArrowUp, IconArrowUpRight, IconBattery, IconCheck, IconChevronDown,
  IconChevronRight, IconCopy, IconDatabase, IconMenu2, IconPlus, IconSignal4g, IconWifi,
} from "@tabler/icons-react"
import { useEffect, useRef, useState, type FormEvent } from "react"
import { Link } from "react-router-dom"
import { BrandMark } from "../layout/Brand"
import { LandingSampleData, type SampleDataView } from "./LandingSampleData"
import { formatSampleValue, samples, type Sample, type SampleTableName } from "./sampleData"

const chartPrompt = "Show that as a bar chart."
const samplePlans = {
  answer: [
    { label: "Checking your question…", duration: 420 },
    { label: "Looking up sample results…", duration: 510 },
    { label: "Preparing your answer…", duration: 390 },
  ],
  chart: [{ label: "Drawing your chart…", duration: 650 }],
}
type Progress = { kind: keyof typeof samplePlans; step: number }

function normalizeQuestion(question: string) {
  return question.trim().toLowerCase().replace(/[.!?]+$/, "").replace(/\s+/g, " ")
}

function SampleProgress({ label }: { label: string }) {
  return (
    <p role="status" className="flex min-h-7 items-center gap-2.5 text-sm text-muted">
      <span aria-hidden="true" className="inline-flex gap-1 rounded-full bg-accent-soft p-2">
        {[0, 120, 240].map((delay) => <span key={delay} className="sample-dot size-1.5 rounded-full bg-accent" style={{ animationDelay: `${delay}ms` }} />)}
      </span>
      {label}
    </p>
  )
}

function SampleResults({ sample, compact = false }: { sample: Sample; compact?: boolean }) {
  return (
    <table className={`w-full border-collapse text-left tabular-nums ${compact ? "text-[9px] xl:text-[10px]" : "text-[13px]"}`}>
      <caption className="sr-only">Sample query results</caption>
      <thead>
        <tr className="border-y border-demo-edge">
          <th scope="col" className={compact ? "py-1.5 font-medium" : "px-2 py-2 font-medium"}>Delivery city</th>
          <th scope="col" className={`text-right font-medium ${compact ? "" : "px-2 py-2"}`}>{sample.column}</th>
        </tr>
      </thead>
      <tbody>
        {sample.rows.map(([city, value]) => (
          <tr key={city} className="border-b border-demo-edge">
            <td className={compact ? "py-1.5" : "px-2 py-2"}>{city}</td>
            <td className={`text-right ${compact ? "" : "px-2 py-2"}`}>{formatSampleValue(sample, value)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function SampleChart({ sample, compact = false }: { sample: Sample; compact?: boolean }) {
  const title = `${sample.column} by delivery city`
  const max = Math.max(...sample.rows.map(([, value]) => value))

  return (
    <figure aria-label={title} className={`border-t border-demo-edge ${compact ? "pt-2" : "pt-4"}`}>
      {!compact && <figcaption className="text-[15px] font-semibold">{title}</figcaption>}
      <ul className={compact ? "space-y-2" : "mt-4 grid grid-cols-[65px_minmax(0,1fr)_auto] gap-x-2 gap-y-3 sm:grid-cols-[78px_minmax(0,1fr)_auto]"}>
        {sample.rows.map(([city, value]) => (
          <li key={city} className={compact ? "grid grid-cols-[1fr_auto] gap-x-2 gap-y-1 text-[10px]" : "col-span-full grid grid-cols-subgrid items-center text-xs tabular-nums"}>
            <span className="text-demo-muted">{city}</span>
            <span className={`relative border-l border-demo-edge ${compact ? "order-last col-span-2 h-1.5" : "h-4 bg-[repeating-linear-gradient(90deg,transparent_0_calc(25%-1px),#e6e6e3_calc(25%-1px)_25%)]"}`} aria-hidden="true">
              <span className="block h-full bg-accent" style={{ width: `${value / max * 100}%` }} />
            </span>
            <span className="text-right">{formatSampleValue(sample, value)}</span>
          </li>
        ))}
      </ul>
    </figure>
  )
}

function SampleCalculation({ sample, open, onOpenChange, onBrowse }: {
  sample: Sample
  open: boolean
  onOpenChange: (open: boolean) => void
  onBrowse: (table: SampleTableName) => void
}) {
  const [copyStatus, setCopyStatus] = useState("Copy SQL")

  async function copySql() {
    try {
      await navigator.clipboard.writeText(sample.sql)
      setCopyStatus("Copied")
    } catch {
      setCopyStatus("Copy failed")
    }
  }

  return (
    <Collapsible.Root id="sample-calculation" open={open} onOpenChange={onOpenChange} className="scroll-mt-24 overflow-hidden rounded-xl border border-demo-edge bg-white">
      <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5">
        <Collapsible.Trigger className="group flex items-center gap-2 rounded-sm text-sm font-medium hover:text-accent">
          <IconChevronDown size={15} className="-rotate-90 group-data-[state=open]:rotate-0" aria-hidden="true" /> How this was calculated
        </Collapsible.Trigger>
        {sample.currency && <span className="text-xs font-medium text-accent">Captured payments</span>}
      </div>
      <Collapsible.Content className="space-y-4 border-t border-demo-edge p-3.5">
        <div>
          <h4 className="text-sm font-medium">{sample.currency ? "Saved definition used" : "How orders were counted"}</h4>
          <p className="mt-1 text-sm text-demo-muted">{sample.calculation}</p>
        </div>
        <div>
          <h4 className="text-sm font-medium">Date range</h4>
          <p className="mt-1 text-sm text-demo-muted">All dates in the sample.</p>
        </div>
        <div>
          <h4 className="text-sm font-medium">Source tables</h4>
          <ul className="mt-2 flex flex-wrap gap-1.5">
            {sample.tables.map((table) => (
              <li key={table}><button type="button" onClick={() => onBrowse(table)} className="rounded-md border border-demo-edge px-2 py-1 font-mono text-xs text-accent hover:bg-accent-soft">{table}</button></li>
            ))}
          </ul>
        </div>
        <Collapsible.Root defaultOpen className="overflow-hidden rounded-lg border border-demo-edge bg-white">
          <div className="flex flex-wrap items-center justify-between gap-2 bg-demo-panel px-3 py-2 text-[13px]">
            <Collapsible.Trigger className="group inline-flex items-center gap-1.5 rounded-sm font-medium">
              <IconChevronDown size={14} className="-rotate-90 group-data-[state=open]:rotate-0" aria-hidden="true" /> Executed SQL
            </Collapsible.Trigger>
            <button type="button" onClick={() => void copySql()} className="flex items-center gap-1.5 rounded-sm text-xs text-demo-muted hover:text-accent">
              {copyStatus === "Copied" ? <IconCheck size={13} aria-hidden="true" /> : <IconCopy size={13} aria-hidden="true" />}
              <span aria-live="polite">{copyStatus}</span>
            </button>
          </div>
          <Collapsible.Content>
            <pre tabIndex={0} aria-label="SQL used for the sample answer" className="max-h-52 overflow-auto border-t border-demo-edge px-3 py-2.5 font-mono text-xs leading-5 wrap-anywhere whitespace-pre-wrap"><code>{sample.sql}</code></pre>
          </Collapsible.Content>
        </Collapsible.Root>
      </Collapsible.Content>
    </Collapsible.Root>
  )
}

function SamplePhone({ sample, chart, progress }: { sample: Sample | null; chart: boolean; progress: Progress | null }) {
  return (
    <div aria-hidden="true" className="landing-enter pointer-events-none absolute top-9 right-0 z-10 hidden w-[clamp(190px,20vw,250px)] max-w-full select-none [--enter-delay:440ms] [--enter-duration:740ms] [--enter-offset:20px] lg:block xl:top-10">
      <div className="aspect-[1/2.02] rounded-[35px] border border-white/95 bg-white/38 p-[5px] shadow-[0_22px_62px_#28233536,inset_0_0_8px_#ffffffab] backdrop-blur-md xl:rounded-[42px] xl:p-[7px]">
        <div className="flex h-full min-h-0 flex-col overflow-hidden rounded-[29px] border border-demo-ink/17 bg-demo-paper shadow-[inset_0_0_0_1px_#fff] xl:rounded-[34px]">
          <div className="relative flex h-7 shrink-0 items-center justify-between px-3.5 text-[9px] font-semibold tabular-nums xl:h-9 xl:px-4 xl:text-[10px]">
            <span>9:41</span><span className="absolute left-1/2 h-2.5 w-12 -translate-x-1/2 rounded-full bg-demo-ink xl:h-3 xl:w-14" />
            <span className="flex items-center gap-0.5"><IconSignal4g size={9} /><IconWifi size={9} /><IconBattery size={11} /></span>
          </div>
          <div className="flex shrink-0 items-center gap-1.5 border-b border-demo-edge px-2.5 py-2 text-[11px] font-semibold xl:px-3 xl:py-2.5 xl:text-xs">
            <IconMenu2 size={13} className="shrink-0" /><span className="truncate">{sample?.title ?? "New chat"}</span>
          </div>
          <div className="min-h-0 flex-1 overflow-hidden px-2.5 pt-2.5 xl:px-3 xl:pt-3">
            {sample ? (
              <div className="space-y-2 xl:space-y-2.5">
                <p className="ml-auto max-w-[92%] rounded-lg bg-demo-panel px-2 py-1.5 text-[10px] leading-snug xl:px-2.5 xl:py-2 xl:text-[11px]">
                  {progress?.kind === "chart" ? chartPrompt : sample.question}
                </p>
                {progress ? <p className="text-[10px] text-demo-muted">{samplePlans[progress.kind][progress.step].label}</p> : (
                  <>
                    <p className="flex items-center gap-1.5 text-[9px] text-demo-muted xl:text-[10px]"><span className="size-1 rounded-full bg-success" /> Completed · {sample.rows.length} rows</p>
                    <p className="hidden text-[11px] leading-relaxed xl:block">{sample.answer}</p>
                    {chart ? <SampleChart sample={sample} compact /> : <SampleResults sample={sample} compact />}
                    <p className="flex items-center gap-1 rounded-md border border-demo-edge bg-white px-1.5 py-1.5 text-[9px] xl:px-2 xl:py-2 xl:text-[10px]"><IconChevronRight size={10} className="shrink-0" /> How this was calculated</p>
                  </>
                )}
              </div>
            ) : (
              <div className="mx-auto mt-6 space-y-3">
                <p className="text-sm leading-snug font-semibold tracking-tight xl:text-base">What would you like to know about your store?</p>
                <p className="border-y border-demo-edge py-2 text-[10px] text-demo-muted xl:text-[11px]">How many orders were delivered in each city?</p>
              </div>
            )}
          </div>
          <div className="shrink-0 border-t border-demo-edge bg-demo-paper px-2.5 pt-2 xl:px-3">
            <div className="flex items-center justify-between gap-1.5 rounded-lg border border-demo-edge bg-white p-1 pl-2 text-[9px] text-demo-muted xl:text-[10px]">
              <span className="truncate">Ask about your store…</span><span className="grid size-5 shrink-0 place-items-center rounded-md bg-demo-selected"><IconArrowUp size={11} /></span>
            </div>
            <div className="mx-auto mt-2 mb-1.5 h-0.5 w-14 rounded-full bg-demo-ink/80 xl:mt-3 xl:mb-2 xl:w-16" />
          </div>
        </div>
      </div>
    </div>
  )
}

export function LandingDemo() {
  const [sample, setSample] = useState<Sample | null>(samples[0])
  const [view, setView] = useState<"chat" | "data">("chat")
  const [draft, setDraft] = useState("")
  const [chart, setChart] = useState(false)
  const [details, setDetails] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [table, setTable] = useState<SampleTableName>("orders")
  const [dataView, setDataView] = useState<SampleDataView>("schema")
  const [notice, setNotice] = useState("")
  const [progress, setProgress] = useState<Progress | null>(null)
  const [scrollToCalculation, setScrollToCalculation] = useState(false)
  const composer = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (!progress) return
    const plan = samplePlans[progress.kind]
    const timer = window.setTimeout(() => {
      setProgress(progress.step + 1 < plan.length ? { kind: progress.kind, step: progress.step + 1 } : null)
    }, plan[progress.step].duration)
    return () => window.clearTimeout(timer)
  }, [progress])

  useEffect(() => {
    function openCalculation() {
      if (window.location.hash !== "#sample-calculation") return
      setView("chat")
      setSample((current) => current ?? samples[0])
      setProgress(null)
      setDetails(true)
      setScrollToCalculation(true)
    }

    openCalculation()
    window.addEventListener("hashchange", openCalculation)
    return () => window.removeEventListener("hashchange", openCalculation)
  }, [])

  useEffect(() => {
    if (scrollToCalculation && view === "chat" && sample && details) {
      document.getElementById("sample-calculation")?.scrollIntoView({ block: "start" })
      setScrollToCalculation(false)
    }
  }, [scrollToCalculation, view, sample, details])

  function openChat(next: Sample | null) {
    setProgress(null)
    setView("chat")
    setSample(next)
    setDetails(false)
    setChart(false)
    setDraft("")
    setNotice("")
    setSidebarOpen(false)
  }

  function openData(nextView: SampleDataView, nextTable: SampleTableName) {
    setProgress(null)
    setView("data")
    setDataView(nextView)
    setTable(nextTable)
    setSidebarOpen(false)
  }

  function showChart() {
    if (progress) return
    setChart(true)
    setDraft("")
    setNotice("")
    setProgress({ kind: "chart", step: 0 })
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const question = normalizeQuestion(draft)
    if (!question || progress) return
    const match = samples.find((item) => normalizeQuestion(item.question) === question)
    if (match) {
      openChat(match)
      setProgress({ kind: "answer", step: 0 })
    } else if (sample && [normalizeQuestion(chartPrompt), "show that as a chart"].includes(question)) {
      showChart()
    } else {
      setNotice("This demo uses sample questions. Pick one from New chat or Example chats.")
    }
  }

  const title = view === "data" ? "Data" : sample?.title ?? "New chat"
  const draftLink = { pathname: "/chat", search: sample ? new URLSearchParams({ q: sample.question }).toString() : "" }
  const progressLabel = progress ? samplePlans[progress.kind][progress.step].label : ""
  const answerPending = progress?.kind === "answer"

  return (
    <section id="sample-question" aria-label="QueryMind sample demo" className="landing-preview relative mt-[34px] scroll-mt-24 text-demo-ink sm:mt-[43px]">
      <div className="landing-enter rounded-2xl border border-white bg-white/45 p-1 shadow-[0_35px_80px_#33264525] [--enter-delay:300ms] [--enter-duration:770ms] [--enter-offset:24px] sm:rounded-[23px] sm:p-[7px] lg:mr-[13.5%]">
        <div className="overflow-hidden rounded-xl border border-demo-edge bg-demo-paper shadow-sm sm:rounded-[17px]">
          <div className="grid md:min-h-[478px] md:grid-cols-[clamp(164px,18vw,225px)_minmax(0,1fr)]">
            <div className="flex h-12 min-w-0 items-center gap-2 border-b border-demo-edge px-3 md:hidden">
              <button type="button" aria-label={sidebarOpen ? "Close sample navigation" : "Open sample navigation"} aria-expanded={sidebarOpen}
                aria-controls="sample-sidebar" onClick={() => setSidebarOpen((value) => !value)} className="grid size-8 shrink-0 place-items-center rounded-lg hover:bg-demo-selected"><IconMenu2 size={17} aria-hidden="true" /></button>
              <p className="min-w-0 flex-1 truncate text-sm font-medium">{title}</p>
              <span className="shrink-0 text-xs text-demo-muted">Sample preview</span>
            </div>
            <aside id="sample-sidebar" className={`border-b border-demo-edge bg-demo-panel px-3 py-4 md:order-first md:block md:border-r md:border-b-0 ${sidebarOpen ? "block" : "hidden"}`}>
              <p className="mb-4 flex items-center gap-1.5 px-2 text-xl font-semibold tracking-tight"><BrandMark /> QueryMind</p>
              <button type="button" onClick={() => openChat(null)} className="flex h-9 w-full items-center gap-2 rounded-lg border border-demo-edge bg-white px-2.5 text-left text-[13px] font-medium hover:bg-demo-selected">
                <IconPlus size={16} aria-hidden="true" /> New chat
              </button>
              <button type="button" onClick={() => openData("schema", "orders")} aria-pressed={view === "data"}
                className="mt-1.5 flex h-9 w-full items-center gap-2 rounded-lg px-2.5 text-left text-[13px] text-demo-muted hover:bg-demo-selected aria-pressed:bg-demo-selected">
                <IconDatabase size={16} aria-hidden="true" /> Data
              </button>
              <nav aria-label="Sample questions" className="mt-5">
                <p className="mb-1.5 px-2 text-xs font-medium text-demo-muted">Example chats</p>
                {samples.map((item) => (
                  <button key={item.title} type="button" aria-current={view === "chat" && sample === item ? "true" : undefined} onClick={() => openChat(item)}
                    className="block w-full rounded-[7px] px-2 py-2 text-left text-[13px] hover:bg-demo-selected aria-[current=true]:bg-demo-selected aria-[current=true]:font-medium">
                    {item.title}
                  </button>
                ))}
              </nav>
            </aside>

            <div className="flex min-w-0 flex-col">
              <div className="hidden h-12 items-center justify-between border-b border-demo-edge px-6 md:flex">
                <p className="truncate text-sm font-medium">{title}</p>
                <span className="shrink-0 text-xs text-demo-muted">Sample preview</span>
              </div>
              <div className="flex min-w-0 flex-1 flex-col lg:pr-[clamp(76px,8.2vw,116px)]">
                {view === "data" ? <LandingSampleData table={table} view={dataView} onTableChange={setTable} onViewChange={setDataView} /> : (
                  <>
                    {sample ? (
                      <div className="mx-auto w-full max-w-[46rem] flex-1 space-y-3.5 px-4 pt-5 pb-3 sm:px-6">
                        <p className="ml-auto w-fit max-w-[92%] rounded-xl bg-demo-panel px-3.5 py-2.5 text-sm leading-relaxed sm:max-w-[85%]">{sample.question}</p>
                        {answerPending ? <SampleProgress label={progressLabel} /> : (
                          <>
                            <p className="flex items-center gap-2 text-xs text-demo-muted"><span className="size-1.5 rounded-full bg-success" aria-hidden="true" /> Completed · {sample.rows.length} rows</p>
                            <p className="text-sm leading-relaxed">{sample.answer}</p>
                            <SampleResults sample={sample} />
                            <SampleCalculation key={sample.title} sample={sample} open={details} onOpenChange={setDetails} onBrowse={(name) => openData("preview", name)} />
                            {chart && (
                              <>
                                <p className="ml-auto w-fit max-w-[92%] rounded-xl bg-demo-panel px-3.5 py-2.5 text-sm">{chartPrompt}</p>
                                {progress ? <SampleProgress label={progressLabel} /> : <SampleChart sample={sample} />}
                              </>
                            )}
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <button type="button" aria-expanded={chart} disabled={Boolean(progress)}
                                onClick={() => chart ? setChart(false) : showChart()}
                                className="rounded-md border border-demo-edge bg-white px-2.5 py-1.5 text-xs text-demo-muted hover:bg-demo-selected disabled:opacity-50">
                                {chart ? "Hide chart" : "Show as a chart"}
                              </button>
                              <Link to={draftLink} className="inline-flex items-center gap-1.5 rounded-md text-xs font-semibold text-accent hover:underline">
                                Ask this in chat <IconArrowUpRight size={14} aria-hidden="true" />
                              </Link>
                            </div>
                          </>
                        )}
                      </div>
                    ) : (
                      <div className="mx-auto flex min-h-72 w-full max-w-[46rem] flex-1 flex-col justify-center px-4 py-8 sm:px-6">
                        <h3 className="text-[clamp(23px,3.5vw,36px)] leading-tight font-semibold tracking-tight">What would you like to know about your store?</h3>
                        <div className="mt-5 border-t border-demo-edge">
                          {samples.map((item) => (
                            <button key={item.title} type="button" onClick={() => { setDraft(item.question); setNotice(""); composer.current?.focus() }}
                              className="flex w-full items-center justify-between gap-2 rounded-sm border-b border-demo-edge py-2.5 text-left text-sm text-demo-muted hover:text-demo-ink">
                              <span>{item.question}</span><IconArrowRight size={15} className="shrink-0" aria-hidden="true" />
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                    <div className="px-4 pt-2 pb-4 sm:px-6 sm:pb-5">
                      <form onSubmit={submit} className="mx-auto w-full max-w-[42.5rem]">
                        {notice && <p role="status" className="mb-2 text-sm text-demo-muted">{notice}</p>}
                        <div className="flex items-end gap-2 rounded-xl border border-demo-edge bg-white p-1.5 focus-within:border-demo-muted">
                          <textarea ref={composer} aria-label="Ask a sample question" placeholder="Ask about your store…" rows={1} maxLength={4000} value={draft}
                            onChange={(event) => setDraft(event.currentTarget.value)}
                            onKeyDown={(event) => {
                              if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return
                              event.preventDefault()
                              event.currentTarget.form?.requestSubmit()
                            }}
                            className="min-h-9 max-h-28 min-w-0 flex-1 resize-none rounded-md px-2 py-2 text-sm leading-5 placeholder:text-demo-muted focus:outline-none [field-sizing:content]" />
                          <button type="submit" aria-label="Send sample question" disabled={Boolean(progress) || !draft.trim()}
                            className="grid size-9 shrink-0 place-items-center rounded-lg bg-[#262628] text-white hover:bg-demo-ink disabled:bg-demo-selected disabled:text-demo-muted">
                            <IconArrowUp size={17} aria-hidden="true" />
                          </button>
                        </div>
                      </form>
                    </div>
                  </>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
      <SamplePhone sample={sample} chart={chart} progress={progress} />
    </section>
  )
}
