import unittest
from unittest.mock import Mock

from querymind.benchmark import SharedPlans, matching_rows, read_suite, schema_only_context
from querymind.model import QueryPlan
from querymind.schema import Column, MarketplaceSchema, Table
from querymind.sql_policy import validate_sql


class BenchmarkTests(unittest.TestCase):
    def test_reference_suite_contains_sixty_distinct_cases(self):
        cases, references, _ = read_suite()
        self.assertEqual(len(cases), 60)
        self.assertEqual(len(references), 54)
        for case_id, sql in references.items():
            with self.subTest(case_id=case_id):
                validate_sql(sql)

    def test_matching_requires_column_count_and_duplicate_rows(self):
        expected = {"columns": ["city", "amount"], "rows": [["Pune", "4.00"], ["Pune", "4.00"], ["Kochi", 1]]}
        actual = {"columns": ["city", "amount"], "rows": [["Kochi", "1.0"], ["Pune", 4], ["Pune", "4"]],
                  "truncated": False}
        self.assertTrue(matching_rows(actual, expected))
        self.assertFalse(matching_rows({**actual, "rows": actual["rows"][:2]}, expected))
        self.assertFalse(matching_rows({**actual, "truncated": True}, expected))
        self.assertFalse(matching_rows({**actual, "columns": ["city"]}, expected))

    def test_fresh_references_validate_and_currency_comparison_requires_paise(self):
        cases, references, _ = read_suite("reliability")
        self.assertEqual(len(cases), 10)
        self.assertEqual(len(references), 8)
        for case_id, sql in references.items():
            with self.subTest(case_id=case_id):
                validate_sql(sql)
        reference = {"columns": ["amount"], "rows": [["1522843.23"]], "truncated": False}
        rounded = {**reference, "rows": [["1522843.00"]]}
        self.assertFalse(matching_rows(rounded, reference))

    def test_baseline_uses_schema_and_reuses_one_plan_across_snapshots(self):
        schema = MarketplaceSchema(name="marketplace", relationships=[], tables=[
            Table(name="payments", columns=[Column(name="id", data_type="bigint", nullable=False)],
                  primary_key=["id"], definitions=["Business rules should stay out of the baseline."]),
        ])
        context = schema_only_context(schema)
        self.assertIn("marketplace.payments(id bigint)", context)
        self.assertNotIn("Business rules", context)
        provider = Mock()
        provider.plan.return_value = QueryPlan(sql="SELECT 1", prompt_tokens=12, completion_tokens=5)
        adapter = SharedPlans(provider, context)

        adapter.plan(question="Check this", context="Ignored business context")
        adapter.plan(question="Check this", context="Different ignored context")

        provider.plan.assert_called_once_with(question="Check this", context=context, feedback=None)
        self.assertEqual(adapter.usage(), {"requests": 1, "prompt_tokens": 12, "completion_tokens": 5, "rate_limits": 0})

    def test_metric_completion_is_shared_and_reported_separately(self):
        provider = Mock()
        provider.complete.return_value = {"usage": {"prompt_tokens": 9, "completion_tokens": 2}}
        provider.plan.return_value = QueryPlan(sql="SELECT 1", prompt_tokens=12, completion_tokens=5)
        adapter = SharedPlans(provider, None)
        for _ in range(2):
            adapter.complete({"messages": [], "tools": []})
            adapter.plan(question="Compare payments", context="Saved payment definition")

        provider.complete.assert_called_once()
        provider.plan.assert_called_once()
        self.assertEqual(adapter.usage(), {
            "requests": 2, "prompt_tokens": 21, "completion_tokens": 7, "rate_limits": 0,
            "tool_requests": 1, "tool_prompt_tokens": 9, "tool_completion_tokens": 2,
        })
