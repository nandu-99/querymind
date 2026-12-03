import deliveredSql from "./delivered-orders.sql?raw"
import electronicsSql from "./electronics-payments.sql?raw"

export type SampleTableName = keyof typeof sampleTables
export type Sample = {
  title: string
  question: string
  answer: string
  column: string
  calculation: string
  sql: string
  tables: SampleTableName[]
  rows: [string, number][]
  currency?: boolean
}

export const samples: Sample[] = [
  {
    title: "Electronics payments",
    question: "How much did customers pay for orders with electronics in each delivery city?",
    answer: "Bengaluru had the highest total at ₹9,098, followed by Hyderabad and Pune.",
    column: "Amount paid",
    calculation: "Add successful payments for the whole order if it includes at least one electronics item. Count each payment once.",
    sql: electronicsSql.trim(),
    tables: ["payments", "orders", "addresses", "order_items", "products"],
    rows: [["Bengaluru", 9098], ["Hyderabad", 6497], ["Pune", 4399]],
    currency: true,
  },
  {
    title: "Delivered orders",
    question: "How many orders were delivered in each city?",
    answer: "The sample has 22 delivered orders. Bengaluru had 8, and Hyderabad and Pune each had 7.",
    column: "Delivered orders",
    calculation: "Count delivered orders once each and group them by the city on the delivery address.",
    sql: deliveredSql.trim(),
    tables: ["orders", "addresses"],
    rows: [["Bengaluru", 8], ["Hyderabad", 7], ["Pune", 7]],
  },
]

export const sampleTables = {
  orders: { name: "Orders", columns: ["ID", "Delivery address", "Status"], rows: [["1", "1", "Delivered"], ["2", "3", "Delivered"], ["4", "5", "Cancelled"]] },
  addresses: { name: "Addresses", columns: ["ID", "City", "State"], rows: [["1", "Hyderabad", "Telangana"], ["3", "Pune", "Maharashtra"], ["4", "Bengaluru", "Karnataka"]] },
  payments: { name: "Payments", columns: ["Order ID", "Status", "Amount"], rows: [["1", "Captured", "₹1,200"], ["1", "Captured", "₹800"]] },
  order_items: { name: "Order items", columns: ["Order ID", "Item", "Product ID"], rows: [["1", "1", "1"], ["1", "2", "2"], ["1", "3", "3"]] },
  products: { name: "Products", columns: ["ID", "Product", "Category"], rows: [["1", "Wireless Mouse", "Electronics"], ["2", "USB-C Hub", "Electronics"], ["3", "Desk Notebook", "Stationery"]] },
}

const indianNumber = new Intl.NumberFormat("en-IN")

export function formatSampleValue(sample: Sample, value: number) {
  return (sample.currency ? "₹" : "") + indianNumber.format(value)
}
