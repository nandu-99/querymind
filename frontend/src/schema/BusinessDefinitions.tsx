import * as Dialog from "@radix-ui/react-dialog"
import { IconPencil, IconPlus, IconSearch, IconX } from "@tabler/icons-react"
import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react"
import { Link, useSearchParams } from "react-router-dom"
import { PageLoader } from "../components/QueryLoaders"
import { ensureSession, signInAsOwner } from "../lib/session"
import { listDefinitions, saveDefinition, type BusinessDefinition, type DefinitionFields } from "./definitionsApi"

const fields = [
  { key: "name", label: "Name", limit: 100 },
  { key: "meaning", label: "Business meaning", limit: 1000 },
  { key: "calculation", label: "Calculation", limit: 2000 },
  { key: "grain", label: "What gets counted once", limit: 500 },
  { key: "reporting_date", label: "Reporting date", limit: 500 },
] as const

const blank: DefinitionFields = { name: "", meaning: "", calculation: "", grain: "", reporting_date: "", related_tables: [] }
const control = "w-full rounded-md border border-edge bg-white px-2.5 py-2 text-sm text-ink focus-visible:outline-accent"
const button = "inline-flex items-center gap-1.5 rounded-md border border-edge bg-white px-3 py-2 text-sm font-medium hover:bg-selected"
const primary = "inline-flex items-center justify-center gap-1.5 rounded-md bg-accent px-3 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"

export function BusinessDefinitions({ availableTables }: { availableTables: string[] }) {
  const [params, setParams] = useSearchParams()
  const [definitions, setDefinitions] = useState<BusinessDefinition[]>()
  const [search, setSearch] = useState("")
  const [loadError, setLoadError] = useState("")
  const [attempt, setAttempt] = useState(0)
  const [editor, setEditor] = useState<{ definition?: BusinessDefinition }>()
  const [access, setAccess] = useState({ is_owner: false, owner_access_enabled: false })
  const opener = useRef<HTMLButtonElement | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    ensureSession().then((session) => {
      if (!controller.signal.aborted) setAccess(session)
    }).catch(() => {})
    listDefinitions(controller.signal).then((data) => {
      if (!controller.signal.aborted) setDefinitions(data)
    }).catch((cause: unknown) => {
      if (!controller.signal.aborted) setLoadError(cause instanceof Error ? cause.message : "Could not load definitions.")
    })
    return () => controller.abort()
  }, [attempt])

  const needle = search.trim().toLowerCase()
  const visible = definitions?.filter((definition) => [definition.name, definition.meaning, definition.calculation,
    definition.grain, definition.reporting_date, ...definition.related_tables].some((value) => value.toLowerCase().includes(needle))) ?? []
  const selected = visible.find((definition) => definition.id === params.get("definition")) ?? visible[0]

  function select(id: string) {
    const next = new URLSearchParams(params)
    next.set("definition", id)
    setParams(next)
  }

  function saved(definition: BusinessDefinition) {
    setDefinitions((current) => [...(current ?? []).filter((entry) => entry.id !== definition.id), definition]
      .sort((left, right) => left.name.localeCompare(right.name)))
    setSearch("")
    setEditor(undefined)
    select(definition.id)
  }

  return (
    <section aria-label="Business definitions">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <label className="flex w-full max-w-80 items-center gap-2 rounded-md border border-edge bg-white px-2.5 focus-within:border-accent">
          <IconSearch size={16} className="shrink-0 text-muted" />
          <input type="search" aria-label="Search definitions" placeholder="Search definitions…" value={search}
            onChange={(event) => setSearch(event.currentTarget.value)}
            className="w-full min-w-0 py-2 text-sm focus:outline-none" />
        </label>
        {access.is_owner ? <button className={primary} disabled={!definitions} onClick={(event) => {
          opener.current = event.currentTarget
          setEditor({})
        }}>
          <IconPlus size={17} /> Add definition
        </button> : <div className="flex items-center gap-3">
          <span className="text-xs text-muted">Read only</span>
          {access.owner_access_enabled && <OwnerAccess onSignIn={setAccess} />}
        </div>}
      </div>

      {!definitions && !loadError && <PageLoader label="Loading definitions…" className="min-h-40" />}
      {loadError && (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <p role="alert" className="text-error">{loadError}</p>
          <button className="font-medium underline" onClick={() => { setLoadError(""); setAttempt((value) => value + 1) }}>
            Try again
          </button>
        </div>
      )}
      {definitions && !selected && <p role="status" className="rounded-xl border border-edge bg-white px-4 py-6 text-sm text-muted">
        {needle ? "No definitions match your search." : "No business definitions yet."}
      </p>}
      {selected && (
        <div className="grid min-w-0 overflow-hidden rounded-xl border border-edge bg-white lg:grid-cols-[15rem_minmax(0,1fr)]">
          <nav aria-label="Definitions" className="border-b border-edge bg-panel p-2 lg:border-r lg:border-b-0">
            <ul className="flex flex-wrap gap-1 lg:block">
              {visible.map((definition) => (
                <li key={definition.id}>
                  <button aria-pressed={definition.id === selected.id} onClick={() => select(definition.id)}
                    className="w-full rounded-md px-2.5 py-2 text-left text-sm text-muted hover:bg-selected aria-pressed:bg-accent-soft aria-pressed:font-medium aria-pressed:text-accent">
                    {definition.name}
                  </button>
                </li>
              ))}
            </ul>
          </nav>
          <article className="min-w-0">
            <header className="flex flex-wrap items-center justify-between gap-3 border-b border-edge px-4 py-3 sm:px-5">
              <h2 className="text-lg font-semibold wrap-anywhere">{selected.name}</h2>
              {access.is_owner && <button className={button} onClick={(event) => {
                opener.current = event.currentTarget
                setEditor({ definition: selected })
              }}>
                <IconPencil size={16} /> Edit definition
              </button>}
            </header>
            <dl className="divide-y divide-edge px-4 sm:px-5">
              {fields.slice(1).map(({ key, label }) => (
                <div key={key} className="py-3">
                  <dt className="text-xs font-medium text-muted">{label}</dt>
                  <dd className="mt-1 text-sm whitespace-pre-wrap wrap-anywhere">{selected[key]}</dd>
                </div>
              ))}
              <div className="py-3">
                <dt className="text-xs font-medium text-muted">Related tables</dt>
                <dd className="mt-2 flex flex-wrap gap-2">
                  {selected.related_tables.map((table) => availableTables.includes(table)
                    ? <Link key={table} to={{ pathname: "/data/preview", search: `?${new URLSearchParams({ table })}` }}
                      className="rounded-md border border-edge px-2 py-1 font-mono text-xs text-accent hover:bg-selected">{table}</Link>
                    : <span key={table} title="This table is unavailable in the connected schema"
                      className="rounded-md border border-edge px-2 py-1 font-mono text-xs text-muted">{table}</span>)}
                </dd>
              </div>
            </dl>
          </article>
        </div>
      )}
      {editor && <DefinitionEditor existing={editor.definition} availableTables={availableTables}
        onClose={() => setEditor(undefined)} onSaved={saved} restoreFocus={() => opener.current?.focus()} />}
    </section>
  )
}

function OwnerAccess({ onSignIn }: { onSignIn: (session: Awaited<ReturnType<typeof signInAsOwner>>) => void }) {
  const [token, setToken] = useState("")
  const [error, setError] = useState("")
  const [pending, setPending] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setPending(true)
    setError("")
    try {
      onSignIn(await signInAsOwner(token))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not sign in.")
    } finally {
      setPending(false)
    }
  }

  return (
    <Dialog.Root onOpenChange={(open) => {
      if (!open) { setToken(""); setError("") }
    }}>
      <Dialog.Trigger className={button}>Owner access</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-30 bg-black/30" />
        <Dialog.Content className="fixed inset-x-3 top-1/2 z-40 mx-auto max-w-sm -translate-y-1/2 rounded-xl border border-edge bg-white p-5 shadow-xl">
          <Dialog.Title className="font-semibold">Owner access</Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted">Enter the owner token to edit business definitions.</Dialog.Description>
          <form onSubmit={submit} className="mt-4 space-y-3">
            <label className="block space-y-1 text-xs font-medium">
              Owner token
              <input type="password" autoComplete="off" required maxLength={512} disabled={pending} className={control}
                value={token} onChange={(event) => setToken(event.currentTarget.value)} />
            </label>
            {error && <p role="alert" className="text-sm text-error">{error}</p>}
            <div className="flex justify-end gap-2">
              <Dialog.Close className={button} disabled={pending}>Cancel</Dialog.Close>
              <button className={primary} disabled={pending}>{pending ? "Signing in…" : "Sign in"}</button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}

function DefinitionEditor({ existing, availableTables, onClose, onSaved, restoreFocus }: {
  existing?: BusinessDefinition
  availableTables: string[]
  onClose: () => void
  onSaved: (definition: BusinessDefinition) => void
  restoreFocus: () => void
}) {
  const [draft, setDraft] = useState<DefinitionFields>(() => existing ? {
    name: existing.name, meaning: existing.meaning, calculation: existing.calculation,
    grain: existing.grain, reporting_date: existing.reporting_date, related_tables: existing.related_tables,
  } : blank)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState("")
  const tableOptions = [...new Set([...availableTables, ...(existing?.related_tables ?? [])])].sort()

  function toggle(table: string) {
    setDraft((current) => ({ ...current, related_tables: current.related_tables.includes(table)
      ? current.related_tables.filter((value) => value !== table)
      : [...current.related_tables, table] }))
  }

  async function submit() {
    if (saving) return
    if (!draft.related_tables.length || fields.some(({ key }) => !draft[key].trim())) {
      setError("Fill in every field and choose at least one related table.")
      return
    }
    setError("")
    setSaving(true)
    try {
      onSaved(await saveDefinition(draft, existing))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save the definition.")
      setSaving(false)
    }
  }

  return (
    <Dialog.Root open onOpenChange={(open) => { if (!open && !saving) onClose() }}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-30 bg-black/30" />
        <Dialog.Content aria-describedby={undefined} onCloseAutoFocus={(event) => {
          event.preventDefault()
          restoreFocus()
        }}
          className="fixed inset-x-3 top-1/2 z-40 mx-auto max-h-[calc(100dvh-1.5rem)] max-w-xl -translate-y-1/2 overflow-y-auto rounded-xl border border-edge bg-white shadow-xl sm:inset-x-6">
          <header className="flex items-center justify-between gap-3 border-b border-edge px-4 py-3 sm:px-5">
            <Dialog.Title className="font-semibold">{existing ? "Edit definition" : "Add definition"}</Dialog.Title>
            <Dialog.Close aria-label="Close editor" disabled={saving} className="rounded-md p-1 hover:bg-selected">
              <IconX size={18} />
            </Dialog.Close>
          </header>
          <form onSubmit={(event) => { event.preventDefault(); void submit() }}>
            <fieldset disabled={saving} className="space-y-3 px-4 py-4 sm:px-5">
              {fields.map(({ key, label, limit }) => {
                const props = {
                  required: true, value: draft[key], maxLength: limit, className: control,
                  onChange: (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
                    const value = event.currentTarget.value
                    setDraft((current) => ({ ...current, [key]: value }))
                  },
                }
                return (
                  <label key={key} className="block space-y-1">
                    <span className="text-xs font-medium">{label}</span>
                    {key === "name" ? <input {...props} /> : <textarea {...props} rows={2} />}
                  </label>
                )
              })}
              <fieldset>
                <legend className="mb-2 text-xs font-medium">Related tables</legend>
                <div className="flex flex-wrap gap-2">
                  {tableOptions.map((table) => <label key={table} className="flex items-center gap-1.5 rounded-md border border-edge px-2 py-1.5 font-mono text-xs">
                    <input type="checkbox" checked={draft.related_tables.includes(table)} onChange={() => toggle(table)}
                      className="accent-accent" />{table}
                  </label>)}
                </div>
                {tableOptions.length === 0 && <p className="text-sm text-muted">No marketplace tables are available.</p>}
              </fieldset>
              {error && <p role="alert" className="text-sm text-error">{error}</p>}
            </fieldset>
            <footer className="flex justify-end gap-2 border-t border-edge px-4 py-3 sm:px-5">
              <Dialog.Close className={button} disabled={saving}>Cancel</Dialog.Close>
              <button className={primary} disabled={saving}>{saving ? "Saving…" : "Save definition"}</button>
            </footer>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
