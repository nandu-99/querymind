import unittest
from pathlib import Path

from querymind.benchmark import read_suite
from querymind.query_trace import query_trace
from querymind.sql_policy import validate_sql


class QueryTraceTests(unittest.TestCase):
    def test_preserves_scope_grouping_and_date_predicates(self):
        sql = validate_sql("""
            WITH qualifying AS (
                SELECT s.order_id FROM marketplace.shipments s
                WHERE s.status = 'delivered' AND s.delivered_at >= DATE '2026-03-01'
                  AND s.delivered_at < DATE '2026-04-01'
                GROUP BY s.order_id HAVING count(*) >= 2
            )
            SELECT a.city, count(*) FROM qualifying q
            JOIN marketplace.orders o ON o.id = q.order_id AND o.status = 'delivered'
            JOIN marketplace.addresses a ON a.id = o.delivery_address_id
            WHERE a.city = 'Ahmedabad' OR a.city = 'Pune'
            GROUP BY 1
        """)
        trace = query_trace(sql, 2, None)
        self.assertEqual(trace["sql"], sql)
        self.assertEqual(trace["attempt"], 2)
        self.assertEqual(trace["tables"], ["addresses", "orders", "shipments"])
        by_scope = {(clause["scope"], clause["kind"], clause["sql"]) for clause in trace["clauses"]}
        self.assertIn(("qualifying", "Group by", "s.order_id"), by_scope)
        self.assertIn(("qualifying", "Having", "count(*) >= 2"), by_scope)
        self.assertIn(("Main query", "Group by", "a.city"), by_scope)
        self.assertIn(("Main query", "Join condition", "o.status = 'delivered'"), by_scope)
        self.assertIn(("Main query", "Where", "a.city = 'Ahmedabad' OR a.city = 'Pune'"), by_scope)
        self.assertEqual([clause["scope"] for clause in trace["clauses"] if clause["date"]], ["qualifying", "qualifying"])

    def test_relative_bounds_and_timestamp_comparisons_have_distinct_meaning(self):
        sql = validate_sql("""
            SELECT count(*) FILTER (WHERE delivered_at <= promised_delivery_at)
            FROM marketplace.shipments
            WHERE delivered_at >= CURRENT_DATE - INTERVAL '7 days'
        """)
        clauses = query_trace(sql, 1, None)["clauses"]
        self.assertEqual([(clause["kind"], clause["date"]) for clause in clauses], [("Where", True), ("Aggregate filter", False)])

    def test_all_reference_queries_can_generate_a_trace(self):
        references = Path(__file__).resolve().parents[1] / "db" / "reference"
        for reference in references.glob("*.sql"):
            with self.subTest(name=reference.name):
                self.assertTrue(query_trace(validate_sql(reference.read_text()), 1, None)["tables"])

    def test_benchmark_references_can_generate_a_trace(self):
        for suite in ("benchmark", "reliability", "on_time"):
            _, references, _ = read_suite(suite)
            for name, reference in references.items():
                with self.subTest(suite=suite, name=name):
                    self.assertTrue(query_trace(validate_sql(reference), 1, None)["tables"])
