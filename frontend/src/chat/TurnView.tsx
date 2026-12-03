import * as Collapsible from "@radix-ui/react-collapsible"
import { IconCheck, IconChevronDown, IconCopy } from "@tabler/icons-react"
import { useEffect, useState } from "react"
import type { Result, Turn, TurnPerformance } from "./api"
import { formatColumn, formatValue } from "./format"

export function TurnView({ turn }: { turn: Turn }) {
  const latest = turn.events.at(-1)
  const proposed = turn.events.findLast((event) => event.kind === "sql_generated")
  const complete = latest?.kind === "answer_ready" ? latest.data : null
  const status = latest?.kind === "validating" ? "Validating SQL…"
    : latest?.kind === "running" ? "Running query…"
    : latest?.kind === "repairing" ? "Repairing SQL…"
    : turn.status === "queued" ? "Queued…"
    : turn.status === "running" ? "Preparing query…"
    : null

  return (
    <section aria-label="Chat turn" className="space-y-5">
      <p className="ml-auto w-fit max-w-[90%] rounded-xl bg-panel px-4 py-2.5 text-[15px] leading-relaxed wrap-anywhere whitespace-pre-wrap">
        {turn.question}
      </p>
      <div className="space-y-4">
        {proposed?.kind === "sql_generated" && <SqlBlock key={proposed.sequence} sql={proposed.data.sql} />}
        {status && <p role="status" className="border-l-2 border-edge pl-3 text-[13px] text-muted">{status}</p>}
        {complete && (
          <>
            <p role="status" className="flex items-center gap-2 text-[13px] text-muted">
              <span className="size-1.5 rounded-full bg-pine" />
              {complete.result.truncated ? "Showing first" : "Completed ·"} {complete.result.rows.length} {complete.result.rows.length === 1 ? "row" : "rows"} · {complete.duration_ms} ms
            </p>
            <p className="text-[15px] leading-relaxed">{complete.answer}</p>
            <ResultTable result={complete.result} />
            {complete.performance && <PerformanceDetails performance={complete.performance} />}
          </>
        )}
        {(latest?.kind === "clarification" || latest?.kind === "error") && (
          <p role={latest.kind === "error" ? "alert" : undefined}
             className={latest.kind === "error" ? "text-[15px] text-error" : "text-[15px] leading-relaxed"}>
            {latest.data.message}
          </p>
        )}
      </div>
    </section>
  )
}

function PerformanceDetails({ performance }: { performance: TurnPerformance }) {
  const timings = [
    ["Server turn", performance.turn_ms],
    ["SQL generation", performance.sql_generation_ms],
    ["Analytics database", performance.analytics_database_ms],
  ] as const

  return (
    <div>
      <h3 className="text-sm font-medium">Performance</h3>
      <dl className="mt-2 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
        {timings.map(([label, duration]) => (
          <div key={label}>
            <dt className="text-muted">{label}</dt>
            <dd className="font-mono">{duration.toLocaleString("en-IN", { maximumFractionDigits: 2 })} ms</dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 text-xs text-muted">
        Model requests {performance.model_requests} · Analytics queries {performance.analytics_queries} ·{" "}
        Tokens {performance.prompt_tokens} input / {performance.completion_tokens} output
      </p>
    </div>
  )
}

function SqlBlock({ sql, label = "Generated SQL" }: { sql: string; label?: string }) {
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle")
  const [displaySql, setDisplaySql] = useState(sql)

  useEffect(() => {
    let cancelled = false
    import("sql-formatter").then(({ format }) => {
      if (!cancelled) setDisplaySql(format(sql, { language: "postgresql", keywordCase: "upper" }))
    }).catch(() => {
      if (!cancelled) setDisplaySql(sql)
    })
    return () => { cancelled = true }
  }, [sql])

  async function copy() {
    try {
      await navigator.clipboard.writeText(sql)
      setCopyState("copied")
    } catch {
      setCopyState("failed")
    }
  }

  return (
    <Collapsible.Root defaultOpen className="overflow-hidden rounded-xl border border-edge bg-white">
      <div className="flex items-center justify-between gap-3 bg-panel px-3.5 py-2">
        <Collapsible.Trigger className="group flex items-center gap-2 rounded text-[13px] font-medium">
          <IconChevronDown size={15} stroke={1.5} className="-rotate-90 group-data-[state=open]:rotate-0" />
          {label}
        </Collapsible.Trigger>
        <button onClick={() => void copy()} className="flex items-center gap-1.5 rounded text-xs text-muted hover:text-ink">
          {copyState === "copied" ? <IconCheck size={14} stroke={1.5} /> : <IconCopy size={14} stroke={1.5} />}
          {copyState === "copied" ? "Copied" : copyState === "failed" ? "Try copying again" : "Copy SQL"}
        </button>
      </div>
      <Collapsible.Content>
        <pre tabIndex={0} className="max-h-64 overflow-auto border-t border-edge px-4 py-3 font-mono text-[12px] leading-5 wrap-anywhere whitespace-pre-wrap">
          <code>{displaySql}</code>
        </pre>
      </Collapsible.Content>
    </Collapsible.Root>
  )
}

function ResultTable({ result }: { result: Result }) {
  if (!result.rows.length) return null
  const numeric = result.columns.map((column, index) => column.endsWith("_inr") ||
    result.rows.every((row) => row[index] === null || typeof row[index] === "number"))

  return (
    <div tabIndex={0} className="max-h-72 overflow-auto rounded-[1px]">
      <table className="w-full min-w-max border-collapse text-[13px]">
        <caption className="sr-only">Query results</caption>
        <thead className="sticky top-0 bg-paper">
          <tr className="border-y border-edge">
            {result.columns.map((column, index) => (
              <th key={index} scope="col" className={`px-2 py-2 font-medium ${numeric[index] ? "text-right" : "text-left"}`}>
                {formatColumn(column)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {result.rows.map((row, index) => (
            <tr key={index} className="border-b border-edge">
              {row.map((value, column) => (
                <td key={column} className={`px-2 py-2 tabular-nums ${numeric[column] ? "text-right" : "text-left"}`}>
                  {formatValue(value, result.columns[column])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
