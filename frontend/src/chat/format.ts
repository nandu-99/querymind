import type { Scalar } from "./api"

const indianNumber = new Intl.NumberFormat("en-IN")

export function formatColumn(column: string) {
  const title = column.replace(/_inr$/i, "").replaceAll("_", " ")
  return title.charAt(0).toUpperCase() + title.slice(1)
}

export function formatValue(value: Scalar, column: string) {
  if (value === null) return "—"
  if (column.toLowerCase().endsWith("_inr")) {
    const parts = /^(-?)(\d+)(?:\.(\d+))?$/.exec(String(value))
    if (parts) {
      const [, sign, magnitude, fraction] = parts
      const decimals = fraction && !/^0+$/.test(fraction) ? `.${fraction}` : ""
      return `${sign}₹${indianNumber.format(BigInt(magnitude))}${decimals}`
    }
  }
  return typeof value === "number" ? indianNumber.format(value) : String(value)
}
