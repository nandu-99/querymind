import { Link } from "react-router-dom"
import { sampleTables, type SampleTableName } from "./sampleData"

export type SampleDataView = "schema" | "preview" | "definitions"

const views: { id: SampleDataView; title: string }[] = [
  { id: "schema", title: "Schema" },
  { id: "preview", title: "Data preview" },
  { id: "definitions", title: "Business definitions" },
]
const tableNames = Object.keys(sampleTables) as SampleTableName[]

export function LandingSampleData({ table, view, onTableChange, onViewChange }: {
  table: SampleTableName
  view: SampleDataView
  onTableChange: (table: SampleTableName) => void
  onViewChange: (view: SampleDataView) => void
}) {
  const { columns, rows } = sampleTables[table]

  return (
    <div className="mx-auto w-full max-w-[46rem] px-4 py-5 sm:px-6">
      <h3 className="text-2xl leading-tight font-semibold tracking-tight">Data</h3>
      <div role="group" aria-label="Sample data view" className="mt-4 flex flex-wrap gap-x-3 border-b border-demo-edge">
        {views.map(({ id, title }) => (
          <button key={id} type="button" aria-pressed={view === id} onClick={() => onViewChange(id)}
            className="rounded-sm border-b-2 border-transparent py-2 text-[13px] text-demo-muted hover:text-accent aria-pressed:border-accent aria-pressed:text-accent">
            {title}
          </button>
        ))}
      </div>
      {view === "schema" && (
        <div className="py-4">
          <p className="text-sm text-demo-muted">Choose a table to see its sample fields.</p>
          <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Sample tables">
            {tableNames.map((name) => (
              <button key={name} type="button" aria-pressed={table === name} onClick={() => onTableChange(name)}
                className="rounded-md border border-demo-edge px-2 py-1.5 font-mono text-xs hover:bg-demo-panel aria-pressed:bg-demo-selected">
                {name}
              </button>
            ))}
          </div>
          <ul className="mt-3 divide-y divide-demo-edge rounded-lg border border-demo-edge">
            {columns.map((column) => <li key={column} className="px-3 py-2 text-sm">{column}</li>)}
          </ul>
        </div>
      )}
      {view === "preview" && (
        <div className="py-4">
          <label className="flex flex-wrap items-center gap-2 text-sm">
            Table
            <select value={table} onChange={(event) => onTableChange(event.currentTarget.value as SampleTableName)}
              className="rounded-md border border-demo-edge bg-white px-2 py-1.5">
              {tableNames.map((name) => <option key={name} value={name}>{sampleTables[name].name}</option>)}
            </select>
          </label>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <caption className="sr-only">Sample rows from {table}</caption>
              <thead><tr className="border-y border-demo-edge">{columns.map((column) => <th key={column} scope="col" className="px-2 py-2 font-medium">{column}</th>)}</tr></thead>
              <tbody>{rows.map((row) => (
                <tr key={row.join(":")} className="border-b border-demo-edge">
                  {row.map((value, index) => <td key={columns[index]} className="px-2 py-2">{value}</td>)}
                </tr>
              ))}</tbody>
            </table>
          </div>
        </div>
      )}
      {view === "definitions" && (
        <div className="py-4">
          <div className="rounded-lg border border-demo-edge bg-white p-3.5">
            <p className="text-sm font-semibold">Captured payments</p>
            <p className="mt-1.5 text-sm text-demo-muted">Money successfully collected from customers before refunds.</p>
          </div>
        </div>
      )}
      <Link to={view === "definitions" ? "/data/definitions" : `/data/preview?table=${table}`}
        className="inline-flex rounded-sm text-xs font-semibold text-accent hover:underline">
        Open live data
      </Link>
    </div>
  )
}
