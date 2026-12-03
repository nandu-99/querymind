import { useEffect, useState } from "react"
import { Link, Navigate, useParams, useSearchParams } from "react-router-dom"
import { PageLoader } from "../components/QueryLoaders"
import { getSchema, type SchemaDocument } from "./api"
import { BusinessDefinitions } from "./BusinessDefinitions"
import { DataPreview } from "./DataPreview"
import { SchemaBrowser } from "./SchemaBrowser"

export default function DataPage() {
  const { view } = useParams()
  const [params, setParams] = useSearchParams()
  const [schema, setSchema] = useState<SchemaDocument>()
  const [error, setError] = useState("")
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    getSchema(controller.signal).then((document) => {
      if (!controller.signal.aborted) setSchema(document)
    }).catch((cause: unknown) => {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Could not load the schema.")
    })
    return () => controller.abort()
  }, [attempt])

  if (view && view !== "preview" && view !== "definitions") return <Navigate to="/data" replace />

  const selected = params.get("table")
  const table = schema?.tables.find((entry) => entry.name === selected)
    ?? schema?.tables.find((entry) => entry.name === "orders")
    ?? schema?.tables[0]
  const preview = view === "preview"
  const definitions = view === "definitions"
  const tableSearch = table || selected ? `?${new URLSearchParams({ table: table?.name ?? selected ?? "" })}` : ""
  const tabStyle = "-mb-px border-b-2 border-transparent py-2.5 text-[13px] font-medium text-muted hover:text-ink sm:text-sm " +
    "aria-[current=page]:border-accent aria-[current=page]:text-ink"

  return (
    <main className="min-h-0 flex-1 overflow-y-auto overscroll-y-contain">
      <div className="mx-auto w-full max-w-[1180px] px-4 pt-5 pb-10 sm:px-7 sm:pt-8 xl:px-10 xl:pt-10">
        <div className="relative isolate overflow-hidden rounded-2xl border border-white/80 bg-panel px-5 py-6 sm:rounded-3xl sm:px-8 sm:py-8">
          <div aria-hidden="true" className="workspace-data-light pointer-events-none absolute inset-0 -z-10" />
          <h1 className="text-[clamp(34px,4vw,55px)] leading-[1.04] font-[500] tracking-[-.057em]">Browse data</h1>
          <p className="mt-3 max-w-[48ch] text-sm leading-relaxed text-muted sm:text-base">Explore the sample marketplace tables and see what the numbers in your answers mean.</p>
        </div>
        <nav aria-label="Data workspace" className="mt-6 mb-5 flex flex-wrap gap-x-4 border-b border-edge sm:mt-8 sm:gap-x-7">
          <Link className={tabStyle} to={{ pathname: "/data", search: tableSearch }}
            aria-current={view ? undefined : "page"}>Schema</Link>
          <Link className={tabStyle} to={{ pathname: "/data/preview", search: tableSearch }}
            aria-current={preview ? "page" : undefined}>Data preview</Link>
          <Link className={tabStyle} to={{ pathname: "/data/definitions", search: tableSearch }}
            aria-current={definitions ? "page" : undefined}>Business definitions</Link>
        </nav>
        {definitions && <BusinessDefinitions availableTables={schema?.tables.map((entry) => entry.name) ?? []} />}
        {!definitions && !schema && !error && <PageLoader label="Loading tables…" className="min-h-48" />}
        {!definitions && error && (
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <p role="alert" className="text-error">{error}</p>
            <button className="font-medium underline" onClick={() => { setError(""); setAttempt((value) => value + 1) }}>
              Try again
            </button>
          </div>
        )}
        {!definitions && schema && !table && <p className="text-sm text-muted">No marketplace tables are available.</p>}
        {!definitions && schema && table && (preview
          ? <DataPreview key={table.name} table={table} tables={schema.tables} />
          : <SchemaBrowser schema={schema} table={table} onSelect={(name) => setParams({ table: name }, { replace: true })} />)}
      </div>
    </main>
  )
}
