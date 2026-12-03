import { request } from "../lib/api"
import type { Scalar } from "../chat/api"

export type SchemaTable = {
  name: string
  columns: { name: string; data_type: string; nullable: boolean }[]
  primary_key: string[]
  unique_keys: string[][]
  definitions: string[]
}

export type Relationship = {
  name: string
  source_table: string
  target_table: string
  columns: { source: string; target: string }[]
}

export type SchemaDocument = {
  name: string
  tables: SchemaTable[]
  relationships: Relationship[]
}

export function getSchema(signal?: AbortSignal) {
  return request<SchemaDocument>("/api/schema", { signal })
}

export type RowsPage = {
  columns: string[]
  rows: Scalar[][]
  page: number
  page_size: number
  total_rows: number
  matching_rows: number
  has_more: boolean
}

export function getTableRows(table: string, search: string, signal?: AbortSignal) {
  return request<RowsPage>(`/api/data/${encodeURIComponent(table)}/rows?${search}`, { signal })
}
