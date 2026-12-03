import { request } from "../lib/api"

export type DefinitionFields = {
  name: string
  meaning: string
  calculation: string
  grain: string
  reporting_date: string
  related_tables: string[]
}

export type BusinessDefinition = DefinitionFields & { id: string; version: number }

const endpoint = "/api/business-definitions"

export function listDefinitions(signal?: AbortSignal) {
  return request<BusinessDefinition[]>(endpoint, { signal })
}

export function saveDefinition(fields: DefinitionFields, existing?: BusinessDefinition) {
  return request<BusinessDefinition>(existing ? `${endpoint}/${encodeURIComponent(existing.id)}` : endpoint, {
    method: existing ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(existing ? { ...fields, version: existing.version } : fields),
  })
}
