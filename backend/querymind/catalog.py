import json
import re
from collections.abc import Collection
from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogEntry:
    terms: tuple[str, ...]
    tables: tuple[str, ...]
    rule: str
    value_column: str = ""


@dataclass(frozen=True)
class CatalogSnapshot:
    tables: frozenset[str]
    categories: tuple[str, ...] = ()
    cities: tuple[str, ...] = ()


TABLES = {
    "customers": "id (PK), name, created_at. One row per customer.",
    "addresses": "id (PK), customer_id, city, state, postal_code. A customer may have several addresses.",
    "orders": "id (PK), customer_id, delivery_address_id, ordered_at, status (placed, delivered, cancelled).",
    "order_items": "order_id, line_number (together PK), product_id, quantity, unit_price_inr. One row per order line.",
    "products": "id (PK), sku, name, category.",
    "payments": "id (PK), order_id, method (upi, card, wallet, cod), status (pending, failed, captured), "
    "amount_inr, attempted_at, captured_at. One row per payment record, including attempts.",
    "shipments": "id (PK), order_id, status (preparing, in_transit, delivered), promised_delivery_at, "
    "shipped_at, delivered_at. An order may have multiple shipments.",
    "shipment_items": "shipment_id, order_id, line_number (together PK), quantity. One row for each order line "
    "allocated to a shipment.",
    "returns": "id (PK), order_id, status (requested, received), reason, requested_at, received_at.",
    "return_items": "return_id, shipment_id, order_id, line_number, quantity. One row for each returned line "
    "and shipment within a return request.",
    "refunds": "id (PK), return_id, order_id, payment_id, payment_status (captured), amount_inr, refunded_at. "
    "A return can have refund transactions against more than one captured payment.",
}

ENTRIES = (
    CatalogEntry(
        ("payment", "paid", "pay", "captured", "upi", "card", "wallet", "cod", "revenue"),
        ("payments", "orders"),
        "Captured payments in INR are SUM(payments.amount_inr) for status = 'captured'. "
        "An order may have multiple captures. When a question filters orders by an item property, "
        "use EXISTS or a distinct set of order IDs before joining payments. "
        "Payments for orders containing a category refer to the whole orders. "
        "Ask for an allocation rule for payments attributed to individual products or categories. "
        "Use captured_at for reporting when payments were captured.",
    ),
    CatalogEntry(
        ("product", "item", "category", "categories", "merchandise", "order value", "sales", "sku"),
        ("orders", "order_items", "products"),
        "Merchandise value in INR is SUM(order_items.quantity * order_items.unit_price_inr). "
        "Order value is calculated at order grain before averaging. Group purchase periods by ordered_at.",
        value_column="products.category",
    ),
    CatalogEntry(
        ("city", "cities", "state", "address", "delivery", "region"),
        ("orders", "addresses"),
        "Delivery geography comes from orders.delivery_address_id = addresses.id. "
        "Joining a customer's full address history instead can duplicate orders or report the wrong city.",
        value_column="addresses.city",
    ),
    CatalogEntry(
        ("customer", "buyer", "returning", "repeat", "first-time"),
        ("orders", "customers"),
        "Use orders.customer_id = customers.id. Distinguish order count from distinct customer count. "
        "Classify first and repeat purchases using the customer's earlier orders before applying reporting dates.",
    ),
    CatalogEntry(
        ("order", "delivered", "cancelled"),
        ("orders",),
        "Use orders.id for distinct orders. Filter order status when the question specifies one.",
    ),
    CatalogEntry(
        ("shipment", "shipped", "shipping", "late", "on-time", "delivery rate", "delivery performance", "fulfilment"),
        ("orders", "shipments", "shipment_items"),
        "Late-delivery rate at shipment grain is delivered shipments with delivered_at > promised_delivery_at "
        "divided by all delivered shipments. For percentages use 100.0 * late_count / NULLIF(delivered_count, 0). "
        "On-time delivery rate uses the same denominator and counts delivered_at <= promised_delivery_at "
        "in the numerator, including shipments delivered exactly on time. "
        "Use delivered_at for delivery periods. If the user explicitly asks "
        "for an order-level rate, count a delivered order as late when any shipment was late.",
    ),
    CatalogEntry(
        ("return", "returned", "return rate", "partial return", "full return"),
        ("orders", "order_items", "products", "shipments", "shipment_items", "returns", "return_items"),
        "Order return rate is distinct delivered orders with a received return divided by distinct delivered orders "
        "in the same order cohort. For product category return rate, divide received return item quantities "
        "by delivered quantities for that category. For a percentage use "
        "100.0 * received_units / NULLIF(delivered_units, 0). Use two separate aggregates for category unit rates. "
        "Compute delivered units from shipment_items joined to delivered shipments. Compute received units from "
        "return_items INNER JOIN returns filtered to status = 'received'. In each aggregate join its item rows "
        "to order_items on both order_id and line_number, then to products for the category filter. Combine the "
        "aggregates after summing. Joining return items into the delivered denominator can multiply item quantities "
        "when an order line spans multiple shipments.",
    ),
    CatalogEntry(
        ("refund", "refunded", "refund rate", "net collected", "net payments"),
        ("orders", "payments", "refunds", "returns", "return_items", "order_items", "products"),
        "Net collected payments are captured payment amounts minus issued refund amounts. Aggregate payments "
        "and refunds separately before combining them so split payments and returns cannot multiply rows. "
        "Use payments.captured_at and refunds.refunded_at for cash activity periods. Refund rate by order cohort "
        "is issued refund value divided by captured payment value for the same cohort. Ask for an allocation "
        "rule when the request needs to assign payments or issued refund transactions to a particular category "
        "within a mixed order. Returned merchandise value can be computed from return items and their unit prices.",
    ),
)

JOINS = (
    ("orders", "customers", "orders.customer_id = customers.id"),
    ("orders", "addresses", "orders.delivery_address_id = addresses.id"),
    ("orders", "order_items", "orders.id = order_items.order_id (one to many)"),
    ("orders", "payments", "orders.id = payments.order_id (one to many)"),
    ("order_items", "products", "order_items.product_id = products.id"),
    ("addresses", "customers", "addresses.customer_id = customers.id"),
    ("shipments", "orders", "shipments.order_id = orders.id (many to one)"),
    ("shipment_items", "shipments", "shipment_items.shipment_id = shipments.id AND shipment_items.order_id = shipments.order_id"),
    ("shipment_items", "order_items", "shipment_items.order_id = order_items.order_id AND shipment_items.line_number = order_items.line_number"),
    ("returns", "orders", "returns.order_id = orders.id (many to one)"),
    ("return_items", "returns", "return_items.return_id = returns.id AND return_items.order_id = returns.order_id"),
    ("return_items", "shipment_items", "join on shipment_id, order_id, and line_number"),
    ("return_items", "order_items", "return_items.order_id = order_items.order_id AND return_items.line_number = order_items.line_number"),
    ("refunds", "returns", "refunds.return_id = returns.id AND refunds.order_id = returns.order_id"),
    ("refunds", "orders", "refunds.order_id = orders.id (many to one)"),
    ("refunds", "payments", "refunds.payment_id = payments.id AND refunds.order_id = payments.order_id "
     "AND refunds.payment_status = payments.status"),
)


def retrieve_context(
    question: str, available_tables: Collection[str] | None = None, *, catalog: CatalogSnapshot | None = None,
    required_tables: Collection[str] = (),
) -> str:
    question = " ".join(question.casefold().split())
    words = set(re.findall(r"\b[\w-]+\b", question))
    available = catalog.tables if catalog is not None else set(TABLES if available_tables is None else available_tables)
    entries = [entry for entry in ENTRIES if available.issuperset(entry.tables)]
    values = {} if catalog is None else {"products.category": catalog.categories, "addresses.city": catalog.cities}
    matched_values = {
        column: [value for value in candidates if re.search(
            rf"(?<!\w){re.escape(' '.join(value.casefold().split()))}(?!\w)", question,
        )]
        for column, candidates in values.items()
    }
    matches = [
        entry for entry in entries
        if matched_values.get(entry.value_column) or any(
            term in words or f"{term}s" in words or (" " in term and term in question) for term in entry.terms
        )
    ] or entries
    selected = {table for entry in matches for table in entry.tables} | (set(required_tables) & available)
    lines = [f"marketplace.{table}: {description}" for table, description in TABLES.items() if table in selected]
    lines.extend(f"Join: {rule}" for left, right, rule in JOINS if left in selected and right in selected)
    lines.extend(entry.rule for entry in matches)
    for entry in matches:
        if names := matched_values.get(entry.value_column):
            lines.append(f"Exact database spellings mentioned for {entry.value_column}: "
                         f"{json.dumps(names, ensure_ascii=False)}.")
    return "\n".join(lines)
