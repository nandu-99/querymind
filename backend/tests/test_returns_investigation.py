import unittest
from datetime import date
from unittest.mock import Mock

from querymind.catalog import CatalogSnapshot
from querymind.returns_investigation import TABLES, resolve_returns, window_bounds
from querymind.workflow import QueryWorkflow

RANK_QUESTION = "Which delivery city had the highest order return rate for March 2026?"
BREAKDOWN_QUESTION = "Which product categories contributed the most returned units there?"
CATALOG = CatalogSnapshot(frozenset(TABLES), cities=("Guwahati", "Lucknow", "Pune"))


class ReturnsInvestigationTests(unittest.TestCase):
    def test_missing_return_tables_stop_before_model_or_sql_execution(self):
        catalog = CatalogSnapshot(frozenset(TABLES - {"returns", "return_items"}))
        model, executor, metric_tool = Mock(), Mock(), Mock()
        workflow = QueryWorkflow(model, executor, lambda: catalog, metric_tool=metric_tool)
        for question in (RANK_QUESTION, BREAKDOWN_QUESTION):
            with self.subTest(question=question):
                (event,) = workflow.run(question)
                self.assertEqual(event.kind, "error")
                self.assertIn("does not have the returns data", event.data["message"])
        metric_tool.resolve.assert_not_called()
        model.plan.assert_not_called()
        executor.execute.assert_not_called()

    def test_inherits_winning_city_and_order_cohort_from_result(self):
        first = resolve_returns(RANK_QUESTION, CATALOG, None)
        self.assertIn("RANK() OVER", first.sql())
        followup = resolve_returns(BREAKDOWN_QUESTION, CATALOG, first.scope((("Guwahati", "14.40"),)))
        self.assertEqual((followup.city, followup.start, followup.end), ("Guwahati", date(2026, 3, 1), date(2026, 4, 1)))
        self.assertIn("SUM(ri.quantity)", followup.sql())
        self.assertIn("r.status = 'received'", followup.sql())

    def test_explicit_city_or_window_overrides_inherited_scope(self):
        previous = {"start": "2026-03-01", "end": "2026-04-01", "cities": ["Guwahati"], "awaiting_city": False}
        changed = resolve_returns(
            "Which product categories contributed the most returned units in Pune in April 2026?", CATALOG, previous,
        )
        self.assertEqual((changed.city, changed.start, changed.end), ("Pune", date(2026, 4, 1), date(2026, 5, 1)))
        changed = resolve_returns(
            "Which product categories contributed the most returned units there from 2026-04-12 through 2026-04-27?",
            CATALOG, previous,
        )
        self.assertEqual((changed.city, changed.start, changed.end), ("Guwahati", date(2026, 4, 12), date(2026, 4, 28)))
        self.assertIsNone(resolve_returns("How many orders were delivered in Pune in April 2026?", CATALOG, previous))
        self.assertIsNone(resolve_returns(
            "Which delivery city had the highest order return rate for March 2026 for Electronics?", CATALOG, previous,
        ))
        self.assertIsNone(window_bounds("from 2026-04-30 to 2026-04-01"))
