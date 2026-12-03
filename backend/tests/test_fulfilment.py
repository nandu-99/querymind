import os
import unittest
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from querymind.catalog import TABLES, retrieve_context
from querymind.seed_fulfilment import load_fulfilment, verify_fulfilment
from querymind.seed_marketplace import COPY_COLUMNS, load_snapshot
from querymind.sql_policy import validate_sql

REFERENCE = Path(__file__).resolve().parents[1] / "db" / "reference"


class FulfilmentCatalogTests(unittest.TestCase):
    def test_fulfilment_context_tracks_available_tables(self):
        base = retrieve_context("What was the late shipment rate?", COPY_COLUMNS)
        self.assertIn("marketplace.orders:", base)
        self.assertNotIn("marketplace.shipments:", base)
        current = retrieve_context("What was the late shipment rate?", TABLES)
        self.assertIn("marketplace.shipments:", current)
        self.assertIn("delivered_at > promised_delivery_at", current)
        returned = retrieve_context("What percentage of Apparel units were returned?", TABLES)
        self.assertIn("100.0 * received_units / NULLIF(delivered_units, 0)", returned)
        self.assertIn("Use two separate aggregates", returned)
        self.assertIn("return_items INNER JOIN returns filtered to status = 'received'", returned)

    def test_fulfilment_reference_sql_passes_analytics_policy(self):
        for name in ("net_collected_payments.sql", "late_shipment_rate_hyderabad.sql", "apparel_unit_return_rate.sql"):
            with self.subTest(reference=name):
                validate_sql((REFERENCE / name).read_text())


@unittest.skipUnless(os.getenv("QUERYMIND_TEST_FULFILMENT_DATABASE_URL"), "Set the empty fulfilment test database URL.")
class FulfilmentDatabaseTests(unittest.TestCase):
    def test_split_shipments_and_refunds_reconcile_and_reject_failed_capture(self):
        with psycopg.connect(os.environ["QUERYMIND_TEST_FULFILMENT_DATABASE_URL"], row_factory=dict_row) as connection:
            with connection.transaction() as transaction:
                load_snapshot(connection, 1729, 2_000)
                summary = load_fulfilment(connection, 1729)
                self.assertEqual(summary["orders"], 2_000)
                self.assertGreater(summary["split_shipment_orders"], 0)
                self.assertGreater(summary["partial_returns"], 0)
                self.assertGreater(summary["full_returns"], 0)
                self.assertGreater(summary["split_refunds"], 0)
                self.assertEqual(summary["over_refunded_payments"], 0)

                candidate = connection.execute("""
                    SELECT r.id AS return_id, r.order_id, p.id AS payment_id, r.received_at
                    FROM marketplace.returns AS r JOIN marketplace.payments AS p USING (order_id)
                    WHERE p.status = 'failed' AND r.received_at IS NOT NULL LIMIT 1
                    """).fetchone()
                self.assertIsNotNone(candidate)
                with self.assertRaises(psycopg.errors.ForeignKeyViolation), connection.transaction():
                    connection.execute("""
                        INSERT INTO marketplace.refunds (return_id, order_id, payment_id, amount_inr, refunded_at)
                        VALUES (%(return_id)s, %(order_id)s, %(payment_id)s, 1.00, %(received_at)s)
                        """, candidate)

                with connection.transaction() as invalid:
                    connection.execute("""
                        UPDATE marketplace.refunds SET amount_inr = amount_inr + 1000000
                        WHERE id = (SELECT MIN(id) FROM marketplace.refunds)
                        """)
                    with connection.cursor() as cursor, self.assertRaisesRegex(ValueError, "over_refunded_payments"):
                        verify_fulfilment(cursor)
                    raise psycopg.Rollback(invalid)

                with self.assertRaisesRegex(ValueError, "already exists"):
                    load_fulfilment(connection, 1729)
                raise psycopg.Rollback(transaction)
