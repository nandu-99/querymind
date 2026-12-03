import { IconSearch, IconTable } from "@tabler/icons-react"
import { useState } from "react"
import { Link } from "react-router-dom"
import { type Relationship, type SchemaDocument, type SchemaTable } from "./api"
import { SchemaDiagram } from "./SchemaDiagram"

export function SchemaBrowser({ schema, table, onSelect }: {
  schema: SchemaDocument
  table: SchemaTable
  onSelect: (name: string) => void
}) {
  const [search, setSearch] = useState("")
  const searchText = search.trim().toLowerCase()
  const visibleTables = schema.tables.filter((entry) => entry.name.toLowerCase().includes(searchText))
  const relationships = schema.relationships.filter((key) =>
    key.source_table === table.name || key.target_table === table.name)

  return (
    <div className="grid min-w-0 overflow-hidden rounded-2xl border border-edge bg-white xl:grid-cols-[11rem_minmax(0,1fr)_19rem]">
      <nav aria-label="Marketplace tables" className="min-w-0 border-b border-edge p-3 xl:border-r xl:border-b-0">
        <div className="mb-3 flex items-baseline justify-between gap-2 px-1">
          <h2 className="text-sm font-medium">Tables</h2>
          <span className="font-mono text-[11px] text-muted">{schema.tables.length}</span>
        </div>
        <label className="mb-2 flex items-center gap-2 rounded-lg border border-edge bg-paper px-2 py-1.5 focus-within:border-muted">
          <IconSearch size={15} stroke={1.5} className="shrink-0 text-muted" />
          <input
            aria-label="Find a table"
            type="search"
            placeholder="Find a table…"
            value={search}
            onChange={(event) => setSearch(event.currentTarget.value)}
            className="w-full min-w-0 text-[13px] focus-visible:outline-none"
          />
        </label>
        <ul className="flex flex-wrap gap-1 xl:block">
          {visibleTables.map((entry) => (
            <li key={entry.name}>
              <button
                type="button"
                aria-pressed={entry.name === table.name}
                onClick={() => onSelect(entry.name)}
                className="w-full rounded-md px-2 py-2 text-left font-mono text-[12px] text-muted hover:bg-panel aria-pressed:bg-accent-soft aria-pressed:text-accent"
              >
                {entry.name}
              </button>
            </li>
          ))}
        </ul>
        {visibleTables.length === 0 && <p className="px-1 py-2 text-xs text-muted">No matching tables</p>}
      </nav>
      <SchemaDiagram schema={schema} selected={table.name} onSelect={onSelect} />
      <TableDetails key={table.name} table={table} schema={schema.name} relationships={relationships} onSelect={onSelect} />
    </div>
  )
}

function TableDetails({ table, schema, relationships, onSelect }: {
  table: SchemaTable
  schema: string
  relationships: Relationship[]
  onSelect: (name: string) => void
}) {
  const foreignColumns = new Set(relationships.filter((entry) => entry.source_table === table.name)
    .flatMap((entry) => entry.columns.map((column) => column.source)))
  return (
    <section aria-label="Table details" className="min-w-0 border-t border-edge xl:max-h-[37rem] xl:overflow-y-auto xl:border-t-0 xl:border-l">
      <header className="border-b border-edge px-4 py-3.5">
        <p className="font-mono text-[11px] text-muted">{schema}</p>
        <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-mono text-base font-semibold">{table.name}</h2>
          <Link to={{ pathname: "/data/preview", search: `?${new URLSearchParams({ table: table.name })}` }}
            className="inline-flex items-center gap-1.5 rounded-md border border-edge px-2 py-1.5 text-xs font-medium hover:bg-selected">
            <IconTable size={15} stroke={1.5} /> View rows
          </Link>
        </div>
      </header>
      <div className="px-4 py-4">
        <h3 className="mb-2 text-sm font-medium">Columns</h3>
        <table className="w-full table-fixed text-xs">
          <thead className="border-b border-edge text-left text-muted">
            <tr>
              <th scope="col" className="w-[52%] py-1.5 font-medium">Name</th>
              <th scope="col" className="w-[34%] py-1.5 font-medium">Type</th>
              <th scope="col" className="py-1.5 text-right font-medium">Key</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-edge font-mono text-[11px]">
            {table.columns.map((column) => {
              const keys = [table.primary_key.includes(column.name) ? "PK" : "", foreignColumns.has(column.name) ? "FK" : ""]
                .filter(Boolean).join(" · ")
              return (
                <tr key={column.name}>
                  <td className="py-2 pr-2 wrap-anywhere" title={column.nullable ? "Nullable" : "Required"}>{column.name}</td>
                  <td className="py-2 pr-2 whitespace-normal text-muted">{column.data_type}</td>
                  <td className="py-2 text-right text-accent">{keys || "—"}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {table.primary_key.length > 1 && <p className="mt-3 text-xs text-muted">Composite primary key <code>{table.primary_key.join(", ")}</code></p>}
        {table.unique_keys.length > 0 && (
          <div className="mt-4">
            <h3 className="mb-2 text-sm font-medium">Unique keys</h3>
            {table.unique_keys.map((key) => <p key={key.join(",")} className="mb-1 font-mono text-[11px] text-muted">{key.join(", ")}</p>)}
          </div>
        )}
        {relationships.length > 0 && (
          <div className="mt-5 border-t border-edge pt-4">
            <h3 className="mb-2 text-sm font-medium">Foreign key relationships</h3>
            <ul className="divide-y divide-edge">
              {relationships.map((key) => {
                const related = key.source_table === table.name ? key.target_table : key.source_table
                return (
                  <li key={`${key.source_table}.${key.name}`} className="py-2">
                    <button onClick={() => onSelect(related)} className="rounded font-mono text-xs text-accent hover:underline">
                      {related}
                    </button>
                    {key.columns.length > 1 && <span className="ml-2 text-[11px] text-muted">Composite key</span>}
                    <ul className="mt-1 space-y-1 font-mono text-[10px] text-muted">
                      {key.columns.map((column) => (
                        <li key={column.source} className="wrap-anywhere">
                          {key.source_table}.{column.source} → {key.target_table}.{column.target}
                        </li>
                      ))}
                    </ul>
                  </li>
                )
              })}
            </ul>
          </div>
        )}
        {table.definitions.length > 0 && (
          <div className="mt-5 border-t border-edge pt-4">
            <h3 className="mb-2 text-sm font-medium">Business definitions</h3>
            <ul className="space-y-3 text-xs leading-relaxed text-muted">
              {table.definitions.map((definition) => <li key={definition}>{definition}</li>)}
            </ul>
          </div>
        )}
      </div>
    </section>
  )
}
