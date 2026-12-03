import { useEffect, useState } from "react"
import { Link, Navigate, useParams, useSearchParams } from "react-router-dom"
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
  const tabStyle = "border-b-2 px-3 pb-2.5 pt-1 text-sm font-medium text-muted hover:text-ink " +
    "aria-[current=page]:border-pine aria-[current=page]:text-ink"

  return (
    <main className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto max-w-[92rem] px-4 py-7 sm:px-7 sm:py-9">
        <h1 className="text-[clamp(1.8rem,5vw,2.25rem)] leading-tight font-semibold tracking-[-0.04em]">Data</h1>
        <nav aria-label="Data workspace" className="mt-5 mb-5 flex gap-1 border-b border-edge">
          <Link className={`${tabStyle} border-transparent`} to={{ pathname: "/data", search: tableSearch }}
            aria-current={view ? undefined : "page"}>Schema</Link>
          <Link className={`${tabStyle} border-transparent`} to={{ pathname: "/data/preview", search: tableSearch }}
            aria-current={preview ? "page" : undefined}>Data preview</Link>
          <Link className={`${tabStyle} border-transparent`} to={{ pathname: "/data/definitions", search: tableSearch }}
            aria-current={definitions ? "page" : undefined}>Business definitions</Link>
        </nav>
        {definitions && <BusinessDefinitions availableTables={schema?.tables.map((entry) => entry.name) ?? []} />}
        {!definitions && !schema && !error && <p role="status" className="text-sm text-muted">Loading tables…</p>}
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
