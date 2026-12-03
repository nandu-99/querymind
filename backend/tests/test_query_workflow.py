import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from querymind.catalog import TABLES, CatalogSnapshot, retrieve_context
from querymind.database import PostgresExecutor, QueryExecutionError, QueryResult
from querymind.model import GroqQueryModel, QueryPlan
from querymind.sql_policy import RejectedSQL, validate_sql
from querymind.workflow import QueryWorkflow

QUESTION = "How much did customers pay for orders containing electronics, by delivery city?"
REFERENCE_SQL = (Path(__file__).resolve().parents[1] / "db/reference/electronics_payments_by_city.sql").read_text()


class WorkflowTests(unittest.TestCase):
    def test_catalog_matches_names_and_supplies_join_paths(self):
        catalog = CatalogSnapshot(frozenset(TABLES), ("Home and Kitchen", "Grocery"), ("Chennai", "New Delhi"))
        model = Mock()
        model.plan.return_value = QueryPlan(clarification="Which date range?")
        executor = Mock()
        workflow = QueryWorkflow(model, executor, lambda: catalog)

        list(workflow.run("How many HOME and  Kitchen units went to new delhi?"))

        context = model.plan.call_args.kwargs["context"]
        self.assertIn('products.category: ["Home and Kitchen"]', context)
        self.assertIn('addresses.city: ["New Delhi"]', context)
        self.assertIn("orders.delivery_address_id = addresses.id", context)
        self.assertIn("orders.id = order_items.order_id", context)
        self.assertIn("order_items.product_id = products.id", context)
        self.assertNotIn("Grocery", context)

        context = retrieve_context("How many orders to Chennaiwest?", catalog=catalog)
        self.assertNotIn("marketplace.addresses", context)
        self.assertNotIn("Chennai", context)

    def test_milestone_turn_retrieves_payment_and_join_rules(self):
        model = Mock()
        model.plan.return_value = QueryPlan(sql=REFERENCE_SQL)
        executor = Mock()
        executor.execute.return_value = QueryResult(("delivery_city", "captured_amount_inr"), (("Pune", "4399.00"),))

        events = list(QueryWorkflow(model, executor).run(QUESTION))

        context = model.plan.call_args.kwargs["context"]
        self.assertIn("marketplace.payments:", context)
        self.assertIn("orders.delivery_address_id = addresses.id", context)
        self.assertIn("use EXISTS", context)
        self.assertEqual([event.kind for event in events], ["sql_generated", "validating", "running", "answer_ready"])
        self.assertIn("4399.00 INR", events[-1].data["answer"])
        self.assertEqual(events[-1].data["result"]["rows"], (("Pune", "4399.00"),))

    def test_ambiguous_question_can_stop_for_clarification(self):
        model = Mock()
        model.plan.return_value = QueryPlan(clarification="Do you mean merchandise value or captured payments?")
        executor = Mock()

        events = list(QueryWorkflow(model, executor).run("What was our revenue?"))

        self.assertEqual([event.kind for event in events], ["clarification"])
        executor.execute.assert_not_called()

    def test_performance_comparison_without_measure_does_not_plan_sql(self):
        model, executor, load_catalog = Mock(), Mock(), Mock()
        workflow = QueryWorkflow(model, executor, load_catalog)
        for question in (
            "Which delivery city performed better in March 2026, Kochi or New Delhi?",
            "Show the top-performing delivery cities in March.",
            "Which city performed better on delivered orders?",
            "Did Kochi or New Delhi fare better in March?",
        ):
            with self.subTest(question=question):
                (event,) = workflow.run(question, previous_question="Show captured revenue in another region.")
                self.assertEqual(event.kind, "clarification")
                self.assertEqual(event.data["performance_question"], question)
                self.assertIn("Should I compare by", event.data["message"])
        model.plan.assert_not_called()
        executor.execute.assert_not_called()
        load_catalog.assert_not_called()

    def test_comparison_uses_explicit_or_inherited_metric(self):
        for question, previous in (
            ("Which city performed better by delivered orders?", None),
            ("Which delivery city performed better by on-time delivery rate?", None),
            ("What about March instead? Which city performed better?", "Show on-time delivery rate for Kochi and New Delhi."),
        ):
            with self.subTest(question=question):
                model, executor = Mock(), Mock()
                model.plan.return_value = QueryPlan(sql=REFERENCE_SQL)
                executor.execute.return_value = QueryResult(("count",), ((2,),))
                events = list(QueryWorkflow(model, executor).run(question, previous_question=previous))
                self.assertEqual(events[-1].kind, "answer_ready")
                model.plan.assert_called_once()

    def test_new_question_does_not_adopt_pending_comparison_scope(self):
        model, executor = Mock(), Mock()
        model.plan.return_value = QueryPlan(sql=REFERENCE_SQL)
        executor.execute.return_value = QueryResult(("count",), ((2,),))
        prior_question = "Which city performed better in March 2026, Kochi or New Delhi?"
        question = "How many customers registered in June?"

        events = list(QueryWorkflow(model, executor).run(
            question, previous_question=prior_question, pending_performance_question=prior_question,
        ))

        self.assertEqual(events[-1].kind, "answer_ready")
        self.assertEqual(model.plan.call_args.kwargs["question"], question)

    def test_disallowed_statement_never_reaches_executor(self):
        model = Mock()
        model.plan.return_value = QueryPlan(sql="CREATE TABLE summary (total numeric)")
        executor = Mock()

        events = list(QueryWorkflow(model, executor).run("Create a summary."))

        self.assertEqual([event.kind for event in events], ["sql_generated", "validating", "error"])
        executor.execute.assert_not_called()
        model.plan.assert_called_once()

    def test_repair_runs_once_and_resubmits_through_validation(self):
        model = Mock()
        model.plan.side_effect = [QueryPlan(sql="SELECT total FROM marketplace.payments"), QueryPlan(sql=REFERENCE_SQL)]
        executor = Mock()
        executor.execute.side_effect = [
            QueryExecutionError("Unresolved column", repair_hint="column total does not exist"),
            QueryExecutionError("Unresolved column", repair_hint="another error"),
        ]

        events = list(QueryWorkflow(model, executor).run(QUESTION))

        self.assertEqual([event.kind for event in events], [
            "sql_generated", "validating", "running", "repairing", "sql_generated", "validating", "running", "error",
        ])
        self.assertIn("column total does not exist", model.plan.call_args.kwargs["feedback"])
        self.assertEqual(executor.execute.call_count, 2)

    def test_semantic_retry_that_still_fails_never_executes(self):
        rounded = QueryPlan(sql="SELECT round(sum(p.amount_inr)) FROM marketplace.payments p")
        for second_plan in (rounded, QueryPlan(sql="DELETE FROM marketplace.payments")):
            with self.subTest(second_plan=second_plan):
                model = Mock()
                model.plan.side_effect = [rounded, second_plan]
                executor = Mock()

                events = list(QueryWorkflow(model, executor).run("What was the exact captured amount in INR?"))

                self.assertEqual([event.kind for event in events], [
                    "sql_generated", "validating", "repairing", "sql_generated", "validating", "error",
                ])
                self.assertIn("Preserve paise", model.plan.call_args.kwargs["feedback"])
                executor.execute.assert_not_called()

    def test_reporting_timezone_is_repaired_before_execution(self):
        model = Mock()
        converted = (
            "SELECT count(*) FROM marketplace.orders WHERE ordered_at AT TIME ZONE 'Asia/Kolkata' "
            ">= DATE '2026-05-01'"
        )
        local_bounds = (
            "SELECT count(*) FROM marketplace.orders WHERE ordered_at >= DATE '2026-05-01' "
            "AND ordered_at < DATE '2026-06-01'"
        )
        executor = Mock()
        executor.execute.return_value = QueryResult(("count",), ((2,),))
        for follow_up, terminal in ((local_bounds, "answer_ready"), (converted, "error")):
            with self.subTest(terminal=terminal):
                model.reset_mock()
                executor.reset_mock()
                model.plan.side_effect = [QueryPlan(sql=converted), QueryPlan(sql=follow_up)]

                events = list(QueryWorkflow(model, executor).run("Count orders placed during May 2026."))

                self.assertEqual(events[-1].kind, terminal)
                self.assertEqual([event.kind for event in events].count("repairing"), 1)
                self.assertIn("inclusive DATE start and exclusive DATE end", model.plan.call_args.kwargs["feedback"])
                if terminal == "answer_ready":
                    executor.execute.assert_called_once_with(validate_sql(local_bounds))
                else:
                    executor.execute.assert_not_called()

    @patch("querymind.model.urlopen")
    def test_groq_adapter_requests_a_structured_plan(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({
            "choices": [{"message": {"content": json.dumps({"sql": REFERENCE_SQL, "clarification": ""})}}],
        }).encode()

        plan = GroqQueryModel("test-key").plan(question=QUESTION, context="test catalog")

        self.assertEqual(plan.sql, REFERENCE_SQL.strip())
        request = urlopen.call_args.args[0]
        body = json.loads(request.data)
        self.assertIn("database session already uses Asia/Kolkata", body["messages"][0]["content"])
        self.assertIn("exclusive DATE end", body["messages"][0]["content"])
        self.assertEqual(body["messages"][1]["content"], QUESTION)
        self.assertTrue(body["response_format"]["json_schema"]["strict"])
        self.assertEqual(request.get_header("User-agent"), "QueryMind/0.1")


class SQLPolicyTests(unittest.TestCase):
    def test_reference_and_analytical_cte_are_supported(self):
        validate_sql(REFERENCE_SQL)
        validate_sql(
            "WITH totals AS (SELECT order_id, SUM(amount_inr) AS total_inr FROM marketplace.payments GROUP BY order_id) "
            "SELECT order_id, RANK() OVER (ORDER BY total_inr DESC) FROM totals WHERE total_inr BETWEEN 1 AND 10000"
        )

    def test_policy_rejects_operations_outside_analytics(self):
        for statement in (
            "SELECT 1; SELECT 2",
            "SELECT id INTO copy FROM marketplace.orders",
            "SELECT id FROM marketplace.orders FOR UPDATE",
            "SELECT relname FROM pg_catalog.pg_class",
            "SELECT city FROM addresses",
            "SELECT generate_series(1, 10)",
        ):
            with self.subTest(statement=statement), self.assertRaises(RejectedSQL):
                validate_sql(statement)


@unittest.skipUnless(os.getenv("QUERYMIND_TEST_DATABASE_URL"), "Set QUERYMIND_TEST_DATABASE_URL for PostgreSQL tests.")
class PostgresWorkflowTests(unittest.TestCase):
    def test_catalog_reads_dimension_values_from_the_demo(self):
        executor = PostgresExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"])
        catalog = executor.load_catalog()

        self.assertEqual(catalog.cities, ("Bengaluru", "Hyderabad", "Pune"))
        self.assertIn("Electronics", catalog.categories)
        self.assertNotIn("Grocery", catalog.categories)
        self.assertNotIn("shipments", catalog.tables)

    def test_reference_turn_matches_seed_totals(self):
        model = Mock()
        model.plan.return_value = QueryPlan(sql=REFERENCE_SQL)
        executor = PostgresExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"])

        events = list(QueryWorkflow(model, executor).run(QUESTION))

        self.assertEqual(events[-1].kind, "answer_ready", events)
        self.assertEqual(events[-1].data["result"]["rows"], (
            ("Bengaluru", "9098.00"), ("Hyderabad", "6497.00"), ("Pune", "4399.00"),
        ))

    def test_row_cap_and_empty_result(self):
        executor = PostgresExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"], row_limit=1)
        result = executor.execute(validate_sql(REFERENCE_SQL))
        self.assertEqual(result.rows, (("Bengaluru", "9098.00"),))
        self.assertTrue(result.truncated)

        empty = executor.execute(validate_sql("SELECT id FROM marketplace.orders WHERE id < 0"))
        self.assertEqual(empty.columns, ("id",))
        self.assertEqual(empty.rows, ())
        self.assertFalse(empty.truncated)

    def test_local_month_bounds_and_grouping_at_utc_day_boundary(self):
        executor = PostgresExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"])
        result = executor.execute(validate_sql("""
            WITH events AS (
                SELECT TIMESTAMPTZ '2026-04-30 18:29:59+00' AS happened_at
                UNION ALL SELECT TIMESTAMPTZ '2026-04-30 18:30:00+00'
                UNION ALL SELECT TIMESTAMPTZ '2026-05-31 18:29:59+00'
                UNION ALL SELECT TIMESTAMPTZ '2026-05-31 18:30:00+00'
            )
            SELECT DATE_TRUNC('month', happened_at)::date AS month, count(*)
            FROM events
            WHERE happened_at >= DATE '2026-05-01' AND happened_at < DATE '2026-06-01'
            GROUP BY 1
        """))

        self.assertEqual(result.rows, (("2026-05-01", 2),))
