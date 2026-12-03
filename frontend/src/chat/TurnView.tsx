import * as Collapsible from "@radix-ui/react-collapsible"
import { IconCheck, IconChevronDown, IconCopy, IconLoader2 } from "@tabler/icons-react"
import { lazy, Suspense, useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { BrandMark } from "../layout/Brand"
import type { QueryTrace, Result, Turn, TurnPerformance } from "./api"
import { formatColumn, formatValue } from "./format"

const ResultChart = lazy(() => import("./ResultChart"))

export function TurnView({ turn }: { turn: Turn }) {
  const latest = turn.events.at(-1)
  const metric = turn.events.findLast((event) => event.kind === "metric_selected")
  const proposed = turn.events.findLast((event) => event.kind === "sql_generated")
  const complete = latest?.kind === "answer_ready" ? latest.data : null
  const trace = complete?.trace
  const chart = latest?.kind === "chart_ready" ? latest.data : null
  const status = latest?.kind === "validating" ? "Validating SQL…"
    : latest?.kind === "running" ? "Running query…"
    : latest?.kind === "repairing" ? "Repairing SQL…"
    : turn.status === "queued" ? "Queued…"
    : turn.status === "running" ? "Preparing query…"
    : null

  return (
    <section aria-label="Chat turn" className="space-y-3.5">
      <p className="ml-auto w-fit max-w-[92%] rounded-[17px] rounded-br-md border border-accent/15 bg-[#f2edf7] px-3.5 py-2.5 text-[15px] leading-relaxed wrap-anywhere whitespace-pre-wrap sm:max-w-[85%] sm:px-4">
        {turn.question}
      </p>
      <div className="min-w-0 overflow-hidden rounded-2xl border border-edge bg-white shadow-[0_5px_18px_#33264509]">
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5 border-b border-edge bg-panel/75 px-4 py-2.5 sm:px-5">
          <p className="flex items-center gap-2 text-sm font-semibold tracking-tight">
            <span className="grid size-7 place-items-center rounded-lg bg-ink text-white"><BrandMark className="size-[18px]" /></span>
            QueryMind
          </p>
          {status && <p role="status" className="flex items-center gap-1.5 text-xs text-muted">
            <IconLoader2 size={14} className="text-accent motion-safe:animate-spin" aria-hidden="true" />{status}
          </p>}
          {complete && <p role="status" className="flex items-center gap-1.5 text-xs text-muted">
            <span className="size-1.5 shrink-0 rounded-full bg-success" aria-hidden="true" />
            {complete.result.truncated ? "Showing first" : "Completed ·"} {complete.result.rows.length} {complete.result.rows.length === 1 ? "row" : "rows"} · {complete.duration_ms} ms
          </p>}
        </div>
        <div className="space-y-4 px-4 py-4 empty:hidden sm:px-5 sm:py-5">
          {metric?.kind === "metric_selected" && !trace && (
            <p className="text-[13px] text-muted">
              Metric definition{" "}
              <Link className="font-medium text-accent underline underline-offset-2"
                to={{ pathname: "/data/definitions", search: `?${new URLSearchParams({ definition: metric.data.id })}` }}>
                {metric.data.name}
              </Link>
              <span className="ml-2 text-xs">v{metric.data.version}</span>
            </p>
          )}
          {proposed?.kind === "sql_generated" && !trace && <SqlBlock key={proposed.sequence} sql={proposed.data.sql} />}
          {complete && (
            <>
              <p className="text-[15px] leading-relaxed">{complete.answer}</p>
              <ResultTable result={complete.result} />
              {trace && <CalculationDetails trace={trace} performance={complete.performance} />}
            </>
          )}
          {chart && (
            <>
              <Suspense fallback={<p role="status" className="text-sm text-muted">Loading chart…</p>}>
                <ResultChart chart={chart.chart} />
              </Suspense>
              {chart.performance && (
                <p className="text-xs text-muted">
                  Reused saved rows · {chart.performance.model_requests} model requests · {chart.performance.analytics_queries} analytics queries
                </p>
              )}
            </>
          )}
          {(latest?.kind === "clarification" || latest?.kind === "error") && (
            <p role={latest.kind === "error" ? "alert" : undefined}
               className={latest.kind === "error" ? "text-[15px] text-error" : "text-[15px] leading-relaxed"}>
              {latest.data.message}
            </p>
          )}
        </div>
      </div>
    </section>
  )
}

function CalculationDetails({ trace, performance }: { trace: QueryTrace; performance?: TurnPerformance }) {
  const metric = trace.metric
  const dateConditions = trace.clauses.filter((clause) => clause.date)
  const otherClauses = trace.clauses.filter((clause) => !clause.date)

  return (
    <Collapsible.Root className="overflow-hidden rounded-xl border border-edge bg-paper">
      <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5">
        <Collapsible.Trigger className="group flex items-center gap-2 rounded text-sm font-medium hover:text-accent">
          <IconChevronDown size={15} stroke={1.5} className="-rotate-90 group-data-[state=open]:rotate-0" />
          How this was calculated
        </Collapsible.Trigger>
        {metric && (
          <Link className="text-xs font-medium text-accent underline underline-offset-2"
            to={{ pathname: "/data/definitions", search: `?${new URLSearchParams({ definition: metric.id })}` }}>
            {metric.name} · v{metric.version} used
          </Link>
        )}
      </div>
      <Collapsible.Content className="space-y-4 border-t border-edge px-3.5 py-3.5">
        {metric && (
          <div>
            <h3 className="text-sm font-medium">Saved definition used</h3>
            <p className="mt-1 text-sm text-muted">{metric.calculation}</p>
            <p className="mt-1 text-sm text-muted">{metric.grain} {metric.reporting_date}</p>
          </div>
        )}
        <div>
          <h3 className="text-sm font-medium">Date conditions</h3>
          {dateConditions.length > 0
            ? <><p className="mt-1 text-xs text-muted">Database session time zone Asia/Kolkata</p><TraceClauses clauses={dateConditions} /></>
            : <p className="mt-1 text-sm text-muted">No explicit date window identified in the SQL.</p>}
        </div>
        {otherClauses.length > 0 && (
          <div>
            <h3 className="text-sm font-medium">Filters and grouping</h3>
            <TraceClauses clauses={otherClauses} />
          </div>
        )}
        {trace.tables.length > 0 && (
          <div>
            <h3 className="text-sm font-medium">Source tables</h3>
            <ul className="mt-2 flex flex-wrap gap-2">
              {trace.tables.map((table) => (
                <li key={table}>
                  <Link to={{ pathname: "/data/preview", search: `?${new URLSearchParams({ table })}` }}
                    className="inline-block rounded-md border border-edge px-2 py-1 font-mono text-xs text-accent hover:bg-selected">
                    {table}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}
        <SqlBlock sql={trace.sql} label={trace.attempt > 1 ? `Executed SQL · attempt ${trace.attempt}` : "Executed SQL"} />
        {performance && <PerformanceDetails performance={performance} />}
      </Collapsible.Content>
    </Collapsible.Root>
  )
}

function PerformanceDetails({ performance }: { performance: TurnPerformance }) {
  const timings = [
    ["Server turn", performance.turn_ms],
    ["Glossary lookup", performance.glossary_lookup_ms],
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

function TraceClauses({ clauses }: { clauses: QueryTrace["clauses"] }) {
  return (
    <ul className="mt-2 divide-y divide-edge rounded-md border border-edge">
      {clauses.map((clause, index) => (
        <li key={index} className="px-2.5 py-2">
          <p className="mb-1 text-xs text-muted">{clause.scope} · {clause.kind}</p>
          <code className="text-xs wrap-anywhere whitespace-pre-wrap">{clause.sql}</code>
        </li>
      ))}
    </ul>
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
    <div tabIndex={0} className="max-h-72 overflow-auto rounded-xl border border-edge focus-visible:outline-inset">
      <table className="w-full min-w-max border-collapse text-[13px]">
        <caption className="sr-only">Query results</caption>
        <thead className="sticky top-0 bg-panel">
          <tr className="border-b border-edge">
            {result.columns.map((column, index) => (
              <th key={index} scope="col" className={`px-3 py-2 font-medium ${numeric[index] ? "text-right" : "text-left"}`}>
                {formatColumn(column)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {result.rows.map((row, index) => (
            <tr key={index} className="border-b border-edge last:border-0">
              {row.map((value, column) => (
                <td key={column} className={`px-3 py-2 tabular-nums ${numeric[column] ? "text-right" : "text-left"}`}>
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
