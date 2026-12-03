import "@xyflow/react/dist/style.css"
import {
  Controls, Handle, MarkerType, Position, ReactFlow,
  type Edge, type Node, type NodeProps,
} from "@xyflow/react"
import { Dropdown } from "../components/Dropdown"
import type { SchemaDocument, SchemaTable } from "./api"

type TableNode = Node<{ table: SchemaTable; active: boolean; select: (name: string) => void }, "table">

const positions: Record<string, { x: number; y: number }> = {
  customers: { x: 0, y: 0 },
  addresses: { x: 258, y: 0 },
  orders: { x: 129, y: 144 },
  order_items: { x: 0, y: 288 },
  payments: { x: 258, y: 288 },
  products: { x: 0, y: 432 },
  shipments: { x: 516, y: 144 },
  shipment_items: { x: 516, y: 288 },
  returns: { x: 774, y: 144 },
  return_items: { x: 774, y: 288 },
  refunds: { x: 645, y: 432 },
}

const orderPorts = [Position.Top, Position.Bottom].flatMap((side) => [
  { side, id: `${side}-west`, left: "34%" },
  { side, id: `${side}-east`, left: "66%" },
])

function TableCard({ data }: NodeProps<TableNode>) {
  const { table, active, select } = data
  const ports = Object.values(Position).map((side) => ({ side, id: String(side), left: undefined as string | undefined }))
  if (table.name === "orders") ports.push(...orderPorts)

  return (
    <div className={`relative w-44 rounded-lg border bg-white ${active ? "border-accent" : "border-edge"}`}>
      <button
        type="button"
        aria-label={`Inspect ${table.name}`}
        aria-pressed={active}
        onClick={(event) => {
          event.stopPropagation()
          select(table.name)
        }}
        className={`nodrag w-full rounded-lg text-left ${active ? "text-ink" : "text-muted hover:text-ink"}`}
      >
        <span className={`block rounded-t-lg border-b border-edge px-3 py-2 font-mono text-[13px] font-semibold ${active ? "bg-accent-soft text-accent" : "bg-panel"}`}>
          {table.name}
        </span>
        <span className="block space-y-0.5 px-3 py-2 font-mono text-[11px]">
          {table.columns.slice(0, 3).map((column) => <span key={column.name} className="block truncate">{column.name}</span>)}
        </span>
      </button>
      {ports.map(({ side, id, left }) => (
        <span key={id} aria-hidden="true">
          <Handle type="source" id={`source-${id}`} position={side} style={{ opacity: 0, left }} />
          <Handle type="target" id={`target-${id}`} position={side} style={{ opacity: 0, left }} />
        </span>
      ))}
    </div>
  )
}

const nodeTypes = { table: TableCard }

export function SchemaDiagram({ schema, selected, onSelect }: {
  schema: SchemaDocument
  selected: string
  onSelect: (name: string) => void
}) {
  const nodes: TableNode[] = schema.tables.map((table, index) => ({
    id: table.name,
    type: "table",
    position: positions[table.name] ?? { x: (index % 2) * 258, y: 576 + Math.floor(index / 2) * 144 },
    data: { table, active: selected === table.name, select: onSelect },
  }))
  const byName = new Map(nodes.map((node) => [node.id, node.position]))
  const edges: Edge[] = schema.relationships.map((relationship) => {
    const { source_table: source, target_table: target, columns } = relationship
    const from = byName.get(source)!
    const to = byName.get(target)!
    const horizontal = from.y === to.y
    const sourceSide = horizontal ? (from.x < to.x ? Position.Right : Position.Left)
      : from.y < to.y ? Position.Bottom : Position.Top
    const targetSide = horizontal ? (from.x < to.x ? Position.Left : Position.Right)
      : from.y < to.y ? Position.Top : Position.Bottom
    const active = source === selected || target === selected
    const color = active ? "var(--color-accent)" : "#a8a2a0"
    const sourcePort = source === "orders" && !horizontal ? `${sourceSide}-${from.x > to.x ? "west" : "east"}` : sourceSide
    const targetPort = target === "orders" && !horizontal ? `${targetSide}-${from.x < to.x ? "west" : "east"}` : targetSide
    return {
      id: `${source}.${relationship.name}`,
      source,
      target,
      sourceHandle: `source-${sourcePort}`,
      targetHandle: `target-${targetPort}`,
      type: "smoothstep",
      markerEnd: { type: MarkerType.ArrowClosed, color, width: 14, height: 14 },
      style: { stroke: color, strokeWidth: active ? 1.8 : 1.1 },
      className: active ? "active-relationship" : undefined,
      ariaLabel: `${source} to ${target}, ${columns.length} ${columns.length === 1 ? "column" : "columns"}`,
    }
  })

  return (
    <section aria-label="Relationship diagram" className="flex min-w-0 flex-col bg-paper">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 border-b border-edge px-4 py-3">
        <div>
          <h2 className="text-sm font-medium">Relationships</h2>
          <p className="mt-1 text-xs text-muted">{edges.length} {edges.length === 1 ? "foreign key" : "foreign keys"}</p>
        </div>
        <Dropdown label="Go to table" value={selected} onValueChange={onSelect}
          options={schema.tables.map(({ name }) => ({ value: name, label: name }))} className="w-42 font-mono" />
      </div>
      <div className="h-[25rem] min-w-0 xl:h-[34rem]">
        <ReactFlow
          className="schema-flow"
          fitView
          fitViewOptions={{ padding: 0.13, maxZoom: 1 }}
          minZoom={0.3}
          maxZoom={1.6}
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          onNodeClick={(_, node) => onSelect(node.id)}
          nodesDraggable={false}
          nodesConnectable={false}
          nodesFocusable={false}
          edgesFocusable={false}
          elementsSelectable={false}
          zoomOnScroll={false}
          proOptions={{ hideAttribution: true }}
        >
          <Controls showInteractive={false} fitViewOptions={{ padding: 0.13, maxZoom: 1 }} />
        </ReactFlow>
      </div>
    </section>
  )
}
