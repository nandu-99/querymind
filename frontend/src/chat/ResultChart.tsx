import {
  Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts"
import type { Chart } from "./api"
import { formatColumn, formatValue } from "./format"

const colors = ["var(--color-accent)", "#7b7192", "#92775e", "#65768a"]
const tick = { fill: "var(--color-muted)", fontSize: 12 }

export default function ResultChart({ chart }: { chart: Chart }) {
  const { kind, result, label_index, series } = chart
  const columns = result.columns
  const single = series.length === 1
  const title = `${single ? formatColumn(columns[series[0]]) : "Query results"} by ${formatColumn(columns[label_index]).toLowerCase()}`
  const rows = result.rows.map((row) => ({
    label: formatValue(row[label_index], columns[label_index]),
    ...Object.fromEntries(series.map((index) => [`value${index}`, row[index] === null ? null : Number(row[index])])),
  }))
  const formatAxis = (value: number) => single ? formatValue(value, columns[series[0]]) : String(value)
  const tooltip = (
    <Tooltip
      formatter={(value, _name, item) => {
        const columnIndex = Number(String(item.dataKey).slice(5))
        return [formatValue(Number(value), columns[columnIndex]), formatColumn(columns[columnIndex])]
      }}
      contentStyle={{ border: "1px solid var(--color-edge)", borderRadius: 8 }}
    />
  )
  const legend = !single && <Legend wrapperStyle={{ fontSize: 12 }} />

  return (
    <figure aria-label={title}>
      <figcaption className="mb-4 text-[15px] font-semibold">{title}</figcaption>
      <div style={{ height: kind === "bar" ? Math.max(160, Math.min(480, rows.length * 36 + 42)) : 280 }}>
        <ResponsiveContainer width="100%" height="100%">
          {kind === "bar" ? (
            <BarChart data={rows} layout="vertical" margin={{ right: 16 }}>
              <CartesianGrid stroke="var(--color-edge)" horizontal={false} />
              <XAxis type="number" tick={tick} tickFormatter={formatAxis} tickLine={false} />
              <YAxis type="category" dataKey="label" tick={tick} width="auto" tickLine={false} />
              {tooltip}
              {legend}
              {series.map((index, seriesIndex) => (
                <Bar key={index} dataKey={`value${index}`} name={formatColumn(columns[index])}
                     fill={colors[seriesIndex]} maxBarSize={26} isAnimationActive={false} />
              ))}
            </BarChart>
          ) : (
            <LineChart data={rows} margin={{ right: 16 }}>
              <CartesianGrid stroke="var(--color-edge)" vertical={false} />
              <XAxis dataKey="label" tick={tick} tickLine={false} />
              <YAxis tick={tick} width="auto" tickFormatter={formatAxis} tickLine={false} />
              {tooltip}
              {legend}
              {series.map((index, seriesIndex) => (
                <Line key={index} dataKey={`value${index}`} name={formatColumn(columns[index])}
                      stroke={colors[seriesIndex]} strokeWidth={2} isAnimationActive={false} />
              ))}
            </LineChart>
          )}
        </ResponsiveContainer>
      </div>
      {result.truncated && <p className="mt-2 text-xs text-muted">Chart uses the first {rows.length} result rows.</p>}
    </figure>
  )
}
