import unittest

from querymind.benchmark import read_suite
from querymind.sql_policy import validate_sql
from querymind.sql_semantics import (
    CURRENCY_PRECISION_HINT,
    DELIVERY_JOIN_HINT,
    PAYMENT_GRAIN_HINT,
    SHIPMENT_GRAIN_HINT,
    semantic_issue,
)


def check(sql, question=""):
    return semantic_issue(validate_sql(sql), question)


class SQLSemanticTests(unittest.TestCase):
    def test_order_keys_cannot_join_to_address_customer_id(self):
        for table, key in (("orders", "id"), ("shipments", "order_id")):
            with self.subTest(table=table):
                self.assertEqual(check(f"""
                    SELECT a.city FROM marketplace.{table} source
                    JOIN marketplace.addresses a ON a.customer_id = source.{key}
                """), DELIVERY_JOIN_HINT)
        self.assertIsNone(check("""
            SELECT a.city FROM marketplace.orders o JOIN marketplace.addresses a
              ON a.customer_id = o.customer_id AND a.id = o.delivery_address_id
        """))

    def test_city_group_must_not_qualify_orders_by_shipment_count(self):
        sql = """
            SELECT a.city, count(DISTINCT o.id)
            FROM marketplace.orders o
            JOIN marketplace.addresses a ON a.id = o.delivery_address_id
            JOIN marketplace.shipments s ON s.order_id = o.id
            GROUP BY 1 HAVING count(DISTINCT s.id) > 1
        """
        question = "By city, how many orders were split across multiple shipments?"
        self.assertEqual(check(sql, question), SHIPMENT_GRAIN_HINT)
        self.assertIsNone(check(sql, "Which cities had multiple shipments overall?"))

    def test_summing_captures_after_joining_raw_order_lines(self):
        sql = """
            SELECT sum(p.amount_inr) FROM marketplace.orders o
            JOIN marketplace.order_items i ON i.order_id = o.id
            JOIN marketplace.payments p ON p.order_id = o.id
            WHERE p.status = 'captured'
        """
        self.assertEqual(check(sql), PAYMENT_GRAIN_HINT)
        self.assertIsNone(check(sql + " AND i.line_number = 1"))

    def test_currency_totals_preserve_paise_unless_rounding_is_requested(self):
        sql = "SELECT round(sum(p.amount_inr)) FROM marketplace.payments p"
        self.assertEqual(check(sql, "What was the exact captured amount in INR?"), CURRENCY_PRECISION_HINT)
        self.assertEqual(check(sql, "Round the total to two decimals."), CURRENCY_PRECISION_HINT)
        self.assertIsNone(check(sql, "What was the captured amount rounded to the nearest rupee?"))
        self.assertIsNone(check("SELECT round(sum(p.amount_inr), 2) FROM marketplace.payments p"))

    def test_benchmark_references_pass_semantic_checks(self):
        for suite in ("benchmark", "reliability"):
            cases, references, _ = read_suite(suite)
            for case in cases:
                if case.id in references:
                    with self.subTest(case=case.id):
                        self.assertIsNone(check(references[case.id], case.question))
