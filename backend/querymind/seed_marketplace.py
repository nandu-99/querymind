import argparse
import json
import os
from collections.abc import Iterable
from datetime import timedelta
from decimal import Decimal
from itertools import islice

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from .synthetic import END, START, SyntheticMarketplace

COPY_COLUMNS = {
    "customers": ("id", "name", "created_at"),
    "addresses": ("id", "customer_id", "city", "state", "postal_code"),
    "products": ("id", "sku", "name", "category"),
    "orders": ("id", "customer_id", "delivery_address_id", "ordered_at", "status"),
    "order_items": ("order_id", "line_number", "product_id", "quantity", "unit_price_inr"),
    "payments": ("order_id", "method", "status", "amount_inr", "attempted_at", "captured_at"),
}

VERIFY_ORDERS = """
    WITH lines AS (
        SELECT order_id, sum(quantity * unit_price_inr) AS total
        FROM marketplace.order_items GROUP BY order_id
    ), payment_totals AS (
        SELECT order_id, sum(amount_inr) FILTER (WHERE status = 'captured') AS captured,
               count(*) FILTER (WHERE status = 'captured') AS captures,
               min(attempted_at) FILTER (WHERE status = 'failed') AS first_failure,
               max(captured_at) AS last_capture
        FROM marketplace.payments GROUP BY order_id
    )
    SELECT count(*) AS orders,
           count(DISTINCT orders.customer_id) AS purchasing_customers,
           count(DISTINCT address.city) AS delivery_cities,
           count(*) FILTER (WHERE orders.status = 'delivered') AS delivered_orders,
           count(*) FILTER (WHERE orders.status = 'cancelled') AS cancelled_orders,
           count(*) FILTER (WHERE orders.status = 'placed') AS open_orders,
           count(*) FILTER (WHERE payment_totals.captures > 1) AS split_payment_orders,
           count(*) FILTER (WHERE payment_totals.first_failure < payment_totals.last_capture) AS recovered_payment_orders,
           (SELECT count(*) FROM marketplace.order_items) AS order_items,
           (SELECT count(*) FROM marketplace.payments) AS payments,
           count(*) FILTER (
               WHERE lines.total IS NULL OR orders.ordered_at < customers.created_at
               OR orders.ordered_at < %s OR orders.ordered_at >= %s
               OR coalesce(payment_totals.captured, 0) <>
                  CASE WHEN orders.status = 'delivered' THEN lines.total ELSE 0 END
           ) AS invalid_orders
    FROM marketplace.orders AS orders
    JOIN marketplace.customers AS customers ON customers.id = orders.customer_id
    JOIN marketplace.addresses AS address ON address.id = orders.delivery_address_id
    LEFT JOIN lines ON lines.order_id = orders.id
    LEFT JOIN payment_totals ON payment_totals.order_id = orders.id
"""


def load_snapshot(connection: psycopg.Connection, seed: int, order_count: int) -> dict:
    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        tables = [sql.Identifier("marketplace", table) for table in COPY_COLUMNS]
        cursor.execute(sql.SQL("LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE").format(sql.SQL(", ").join(tables)))
        for table in tables:
            cursor.execute(sql.SQL("SELECT EXISTS (SELECT FROM {}) AS occupied").format(table))
            if cursor.fetchone()["occupied"]:
                raise ValueError("The target marketplace is not empty. Use a separate database for each snapshot.")

        dataset = SyntheticMarketplace(seed, order_count)
        _copy(cursor, "customers", (
            (customer.id, customer.name, START + timedelta(days=customer.signup_day)) for customer in dataset.customers
        ))
        _copy(cursor, "addresses", (
            (address.id, customer.id, address.city.name, address.city.state, address.postal_code)
            for customer in dataset.customers for address in customer.addresses
        ))
        _copy(cursor, "products", (
            (product.id, product.sku, product.name, product.category) for product in dataset.products
        ))

        orders = dataset.orders()
        while batch := list(islice(orders, 2_000)):
            _copy(cursor, "orders", (
                (order.id, order.customer_id, order.address_id, order.ordered_at, order.status) for order in batch
            ))
            _copy(cursor, "order_items", (
                (order.id, index, item.product_id, item.quantity, rupees(item.unit_price_paise))
                for order in batch for index, item in enumerate(order.items, start=1)
            ))
            _copy(cursor, "payments", (
                (order.id, payment.method, payment.status, rupees(payment.amount_paise),
                 payment.attempted_at, payment.captured_at)
                for order in batch for payment in order.payments
            ))

        cursor.execute(VERIFY_ORDERS, (START, END))
        summary = cursor.fetchone()
        cursor.execute("""
            SELECT count(*) AS invalid_payments
            FROM marketplace.payments AS payment
            JOIN marketplace.orders AS orders ON orders.id = payment.order_id
            WHERE payment.attempted_at < orders.ordered_at
               OR payment.attempted_at >= %s OR payment.captured_at >= %s
            """, (END, END))
        invalid_payments = cursor.fetchone()["invalid_payments"]
        if summary["orders"] != order_count or summary["invalid_orders"] or invalid_payments:
            raise ValueError("The snapshot failed its order, payment, or timestamp checks.")

        next_ids = {
            "customers": len(dataset.customers) + 1,
            "addresses": dataset.customers[-1].addresses[-1].id + 1,
            "products": len(dataset.products) + 1,
            "orders": order_count + 1,
        }
        for table, next_id in next_ids.items():
            cursor.execute(sql.SQL("ALTER TABLE {} ALTER COLUMN id RESTART WITH {}").format(
                sql.Identifier("marketplace", table), sql.Literal(next_id),
            ))
        cursor.execute(sql.SQL("ANALYZE {}").format(sql.SQL(", ").join(tables)))

        return {
            "seed": seed,
            "start_inclusive": START.isoformat(),
            "end_exclusive": END.isoformat(),
            "customers": len(dataset.customers),
            "addresses": next_ids["addresses"] - 1,
            "products": len(dataset.products),
            **summary,
            "invalid_payments": invalid_payments,
        }


def _copy(cursor: psycopg.Cursor, table: str, rows: Iterable[tuple]) -> None:
    copy_rows(cursor, table, COPY_COLUMNS[table], rows)


def copy_rows(cursor: psycopg.Cursor, table: str, columns: tuple[str, ...], rows: Iterable[tuple]) -> None:
    statement = sql.SQL("COPY {} ({}) FROM STDIN").format(
        sql.Identifier("marketplace", table),
        sql.SQL(", ").join(map(sql.Identifier, columns)),
    )
    with cursor.copy(statement) as copy:
        for row in rows:
            copy.write_row(row)


def rupees(paise: int) -> Decimal:
    return Decimal(paise).scaleb(-2)


def main() -> int:
    parser = argparse.ArgumentParser(description="Load one synthetic marketplace snapshot into an empty database.")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--orders", type=int, default=100_000)
    args = parser.parse_args()
    dsn = os.getenv("QUERYMIND_SEED_DATABASE_URL")
    if not dsn:
        parser.error("Set QUERYMIND_SEED_DATABASE_URL to the connection string for an empty, migrated database.")
    if args.orders < 1:
        parser.error("--orders must be positive.")
    try:
        with psycopg.connect(dsn, connect_timeout=5) as connection:
            summary = load_snapshot(connection, args.seed, args.orders)
    except (ValueError, psycopg.Error) as error:
        detail = str(error) if isinstance(error, ValueError) else error.diag.message_primary
        parser.exit(1, f"Snapshot load failed. {detail or 'Check the database connection and marketplace migration.'}\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
