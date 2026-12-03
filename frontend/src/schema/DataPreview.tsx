import { IconArrowDown, IconArrowUp, IconChevronLeft, IconChevronRight, IconFilter } from "@tabler/icons-react"
import { useEffect, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { getTableRows, type RowsPage, type SchemaTable } from "./api"

const control = "h-9 min-w-0 rounded-md border border-edge bg-white px-2.5 text-sm focus-visible:outline-accent"
const button = `${control} inline-flex items-center justify-center gap-1.5 font-medium hover:bg-selected disabled:opacity-40`
const number = new Intl.NumberFormat("en-IN")

export function DataPreview({ table, tables }: { table: SchemaTable; tables: SchemaTable[] }) {
  const [params, setParams] = useSearchParams()
  const [attempt, setAttempt] = useState(0)
  const [response, setResponse] = useState<{ key: string; data?: RowsPage; error?: string }>()
  const columnNames = new Set(table.columns.map((column) => column.name))
  const sort = params.get("sort") ?? ""
  const requestedFilter = params.get("filter_column") ?? ""
  const filterColumn = columnNames.has(requestedFilter) ? requestedFilter : ""
  const filterValue = filterColumn ? params.get("filter_value") ?? "" : ""
  const pageValue = Number(params.get("page") ?? "1")
  const page = Number.isSafeInteger(pageValue) && pageValue >= 1 && pageValue <= 2_147_483_647 ? pageValue : 1
  const direction = params.get("direction") === "desc" ? "desc" : "asc"
  const query = new URLSearchParams({ page: String(page) })
  if (columnNames.has(sort)) {
    query.set("sort", sort)
    query.set("direction", direction)
  }
  if (filterValue) {
    query.set("filter_column", filterColumn)
    query.set("filter_value", filterValue)
  }

  const requestQuery = query.toString()
  const requestKey = `${table.name}?${requestQuery}:${attempt}`
  const data = response?.key === requestKey ? response.data : undefined
  const error = response?.key === requestKey ? response.error : undefined
  const sortedColumn = query.get("sort") ?? table.primary_key[0] ?? table.columns[0]?.name

  useEffect(() => {
    const controller = new AbortController()
    getTableRows(table.name, requestQuery, controller.signal).then((result) => {
      if (!controller.signal.aborted) setResponse({ key: requestKey, data: result })
    }).catch((cause: unknown) => {
      if (!controller.signal.aborted) {
        setResponse({ key: requestKey, error: cause instanceof Error ? cause.message : "Could not load table rows." })
      }
    })
    return () => controller.abort()
  }, [requestKey, requestQuery, table.name])

  function update(values: Record<string, string>) {
    const next = new URLSearchParams(params)
    next.set("table", table.name)
    for (const [name, value] of Object.entries(values)) {
      if (value) next.set(name, value)
      else next.delete(name)
    }
    setParams(next)
  }

  function orderBy(column: string) {
    const descending = query.has("sort") && direction === "desc"
    update({ sort: column, direction: column === sortedColumn && !descending ? "desc" : "asc", page: "" })
  }

  return (
    <section aria-label="Marketplace rows" className="min-w-0 overflow-hidden rounded-xl border border-edge bg-white">
      <div className="flex flex-wrap items-end gap-3 border-b border-edge px-3 py-3 sm:px-4">
        <label className="flex min-w-0 flex-col gap-1 text-xs font-medium text-muted">
          Table
          <select value={table.name} onChange={(event) => setParams({ table: event.currentTarget.value })}
            className={`${control} font-mono text-ink`}>
            {tables.map((entry) => <option key={entry.name}>{entry.name}</option>)}
          </select>
        </label>
        <FilterForm key={JSON.stringify([filterColumn, filterValue])} table={table} column={filterColumn}
          value={filterValue} onApply={(column, value) => update({ filter_column: column, filter_value: value, page: "" })} />
        {data && <p role="status" className="pb-2 text-sm text-muted tabular-nums sm:ml-auto">
          {filterValue && `${number.format(data.matching_rows)} matched · `}
          {number.format(data.total_rows)} total {data.total_rows === 1 ? "row" : "rows"}
        </p>}
      </div>

      {!data && !error && <p role="status" className="p-4 text-sm text-muted">Loading rows…</p>}
      {error && (
        <div className="flex flex-wrap items-center gap-3 p-4 text-sm">
          <p role="alert" className="text-error">{error}</p>
          <button onClick={() => setAttempt((value) => value + 1)} className="font-medium underline">Try again</button>
        </div>
      )}
      {data && (
        <>
          <div role="region" aria-label={`${table.name} table`} tabIndex={0}
            className="max-h-[34rem] overflow-auto focus-visible:outline-inset focus-visible:outline-accent">
            <table className="w-full border-separate border-spacing-0 text-left font-mono text-xs">
              <thead className="sticky top-0 z-10 bg-panel text-ink">
                <tr>
                  <th scope="col" className="w-px border-r border-b border-edge px-3 py-2 text-right text-muted">#</th>
                  {data.columns.map((column) => {
                    const active = column === sortedColumn
                    const descending = active && query.has("sort") && direction === "desc"
                    return (
                      <th key={column} scope="col" aria-sort={active ? (descending ? "descending" : "ascending") : undefined}
                        className="border-r border-b border-edge p-0 whitespace-nowrap last:border-r-0">
                        <button onClick={() => orderBy(column)} className="flex w-full items-center gap-2 px-3 py-2.5 hover:bg-selected">
                          {column}
                          {active && (descending ? <IconArrowDown size={13} /> : <IconArrowUp size={13} />)}
                        </button>
                      </th>
                    )
                  })}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row, index) => {
                  const number = (data.page - 1) * data.page_size + index + 1
                  return (
                    <tr key={number} className="even:bg-paper hover:bg-selected/50">
                      <th scope="row" className="border-r border-b border-edge px-3 py-2 text-right font-normal text-muted">{number}</th>
                      {row.map((value, index) => (
                        <td key={data.columns[index]} className="max-w-[28rem] border-r border-b border-edge px-3 py-2 whitespace-pre-wrap wrap-anywhere last:border-r-0">
                          {value === null ? <span className="text-muted italic">NULL</span> : String(value)}
                        </td>
                      ))}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          {!data.rows.length && <p role="status" className="px-4 py-7 text-sm text-muted">
            {page > 1 ? "No rows on this page." : filterValue ? "No rows match this filter." : "This table has no rows."}
          </p>}
          <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-edge px-3 py-2.5 sm:px-4">
            <p role="status" className="text-xs text-muted">
              {data.rows.length ? `Rows ${(data.page - 1) * data.page_size + 1}–${(data.page - 1) * data.page_size + data.rows.length}` : `Page ${data.page}`}
            </p>
            <div className="flex gap-2">
              <button className={button} disabled={page <= 1} onClick={() => update({ page: page > 2 ? String(page - 1) : "" })}>
                <IconChevronLeft size={15} /> Previous
              </button>
              <button className={button} disabled={!data.has_more} onClick={() => update({ page: String(page + 1) })}>
                Next <IconChevronRight size={15} />
              </button>
            </div>
          </footer>
        </>
      )}
    </section>
  )
}

function FilterForm({ table, column, value, onApply }: {
  table: SchemaTable
  column: string
  value: string
  onApply: (column: string, value: string) => void
}) {
  const [draftColumn, setDraftColumn] = useState(column || table.primary_key[0] || table.columns[0].name)
  const [draftValue, setDraftValue] = useState(value)
  const contains = table.columns.find((entry) => entry.name === draftColumn)?.data_type === "text"

  return (
    <form className="flex min-w-0 flex-wrap items-end gap-2" onSubmit={(event) => {
      event.preventDefault()
      if (draftValue.trim()) onApply(draftColumn, draftValue.trim())
    }}>
      <label className="flex min-w-0 flex-col gap-1 text-xs font-medium text-muted">
        Filter column
        <select value={draftColumn} onChange={(event) => setDraftColumn(event.currentTarget.value)}
          className={`${control} font-mono text-ink`}>
          {table.columns.map((entry) => <option key={entry.name}>{entry.name}</option>)}
        </select>
      </label>
      <label className="flex min-w-0 flex-col gap-1 text-xs font-medium text-muted">
        {contains ? "Contains" : "Equals"}
        <input value={draftValue} onChange={(event) => setDraftValue(event.currentTarget.value)} maxLength={256}
          className={`${control} w-40 text-ink`} placeholder="Filter value" />
      </label>
      <button className={button} disabled={!draftValue.trim()}><IconFilter size={15} /> Apply filter</button>
      {value && <button type="button" className={button} onClick={() => onApply("", "")}>Clear filter</button>}
    </form>
  )
}
