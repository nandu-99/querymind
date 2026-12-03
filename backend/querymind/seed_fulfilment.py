import argparse
import json
import os
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from random import Random

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from .fulfilment import OBSERVED_BEFORE, Capture, OrderLine, SourceOrder, simulate_order
from .seed_marketplace import copy_rows, rupees

VERIFY = Path(__file__).resolve().parents[1] / "db" / "verify" / "fulfilment.sql"
COLUMNS = {
    "shipments": ("id", "order_id", "status", "promised_delivery_at", "shipped_at", "delivered_at"),
    "shipment_items": ("shipment_id", "order_id", "line_number", "quantity"),
    "returns": ("id", "order_id", "status", "reason", "requested_at", "received_at"),
    "return_items": ("return_id", "shipment_id", "order_id", "line_number", "quantity"),
    "refunds": ("return_id", "order_id", "payment_id", "amount_inr", "refunded_at"),
}
SOURCE = """
    SELECT o.id, o.status, o.ordered_at, a.city,
           COALESCE((
               SELECT jsonb_agg(jsonb_build_array(
                   oi.line_number, oi.quantity, (oi.unit_price_inr * 100)::bigint, p.category
               ) ORDER BY oi.line_number)
               FROM marketplace.order_items AS oi
               JOIN marketplace.products AS p ON p.id = oi.product_id
               WHERE oi.order_id = o.id
           ), '[]'::jsonb) AS lines,
           COALESCE((
               SELECT jsonb_agg(jsonb_build_array(
                   p.id, p.method, (p.amount_inr * 100)::bigint, p.captured_at
               ) ORDER BY p.captured_at, p.id)
               FROM marketplace.payments AS p WHERE p.order_id = o.id AND p.status = 'captured'
           ), '[]'::jsonb) AS captures
    FROM marketplace.orders AS o
    JOIN marketplace.addresses AS a ON a.id = o.delivery_address_id
    ORDER BY o.id
"""


def verify_fulfilment(cursor: psycopg.Cursor) -> dict:
    summary = cursor.execute(VERIFY.read_text(), (OBSERVED_BEFORE,)).fetchone()
    errors = {key: value for key, value in summary.items()
              if value and (key.startswith("invalid_") or key == "over_refunded_payments")}
    if not summary["orders"]:
        raise ValueError("Load the marketplace snapshot first.")
    if errors:
        raise ValueError(f"Fulfilment failed verification ({errors}).")
    return {"observed_before": OBSERVED_BEFORE.isoformat(), **summary}


def load_fulfilment(connection: psycopg.Connection, seed: int) -> dict:
    rng = Random(seed)
    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute("""
            LOCK TABLE marketplace.orders, marketplace.order_items, marketplace.products,
                marketplace.payments, marketplace.addresses IN SHARE MODE
            """)
        tables = [sql.Identifier("marketplace", name) for name in COLUMNS]
        table_list = sql.SQL(", ").join(tables)
        cursor.execute(sql.SQL("LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE").format(table_list))
        for table in tables:
            if cursor.execute(sql.SQL("SELECT EXISTS (SELECT FROM {}) AS loaded").format(table)).fetchone()["loaded"]:
                raise ValueError("Fulfilment already exists in this snapshot.")

        with connection.cursor(name="fulfilment_source", row_factory=dict_row) as source:
            source.execute(SOURCE)
            while batch := source.fetchmany(2_000):
                rows = _generate_batch(batch, rng)
                for table, columns in COLUMNS.items():
                    copy_rows(cursor, table, columns, rows[table])

        summary = verify_fulfilment(cursor)
        for table in ("shipments", "returns"):
            identifier = sql.Identifier("marketplace", table)
            next_id = cursor.execute(sql.SQL("SELECT COALESCE(MAX(id), 0) + 1 AS id FROM {}").format(identifier))
            cursor.execute(sql.SQL("ALTER TABLE {} ALTER COLUMN id RESTART WITH {}").format(
                identifier, sql.Literal(next_id.fetchone()["id"]),
            ))
        cursor.execute(sql.SQL("ANALYZE {}").format(table_list))
        return {"seed": seed, **summary}


def _generate_batch(orders: Iterable[dict], rng: Random) -> dict[str, list[tuple]]:
    rows: dict[str, list[tuple]] = {table: [] for table in COLUMNS}
    for record in orders:
        order = SourceOrder(
            record["id"], record["status"], record["ordered_at"], record["city"],
            tuple(OrderLine(*line) for line in record["lines"]),
            tuple(Capture(payment, method, amount, datetime.fromisoformat(captured))
                  for payment, method, amount, captured in record["captures"]),
        )
        shipments, returned = simulate_order(rng, order)
        for shipment in shipments:
            rows["shipments"].append((shipment.id, order.id, shipment.status, shipment.promised_at,
                                      shipment.shipped_at, shipment.delivered_at))
            rows["shipment_items"].extend((shipment.id, order.id, line, quantity) for line, quantity in shipment.items)
        if returned is None:
            continue
        status = "received" if returned.received_at is not None else "requested"
        rows["returns"].append((order.id, order.id, status, returned.reason, returned.requested_at, returned.received_at))
        rows["return_items"].extend((order.id, shipment, order.id, line, quantity)
                                    for shipment, line, quantity in returned.items)
        rows["refunds"].extend((order.id, order.id, refund.payment_id, rupees(refund.amount_paise), refund.refunded_at)
                               for refund in returned.refunds)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Backfill or verify shipment, return, and refund data for a snapshot.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seed", type=int, help="Load fulfilment rows with the given seed.")
    mode.add_argument("--verify-only", action="store_true", help="Verify existing records using the read-only connection.")
    args = parser.parse_args()
    key = "QUERYMIND_DATABASE_URL" if args.verify_only else "QUERYMIND_SEED_DATABASE_URL"
    dsn = os.getenv(key)
    if not dsn:
        parser.error(f"Set {key} to the snapshot database connection string.")
    try:
        with psycopg.connect(dsn, connect_timeout=5, row_factory=dict_row) as connection:
            if args.verify_only:
                connection.read_only = True
                with connection.cursor() as cursor:
                    summary = verify_fulfilment(cursor)
            else:
                summary = load_fulfilment(connection, args.seed)
    except (ValueError, psycopg.Error) as error:
        detail = str(error) if isinstance(error, ValueError) else error.diag.message_primary
        parser.exit(1, f"Fulfilment failed. {detail or 'Check the snapshot connection and migration.'}\n")
    print(json.dumps(summary, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
