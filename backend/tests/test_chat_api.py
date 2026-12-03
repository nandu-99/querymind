import json
import os
import socket
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from io import BytesIO
from threading import Event, Thread
from unittest.mock import Mock, patch
from uuid import uuid4

import psycopg
import uvicorn
from fastapi.testclient import TestClient

from querymind.api import build_app
from querymind.chat.store import ChatSession, ChatStore
from querymind.data_preview import data_preview_router
from querymind.database import PostgresExecutor, QueryResult
from querymind.metric_tool import MetricDefinitionTool
from querymind.model import GroqQueryModel, QueryPlan
from querymind.sessions import OWNER_COOKIE, SESSION_COOKIE, SESSION_SECONDS, SessionAccess
from querymind.sql_policy import validate_sql
from querymind.sql_semantics import DELIVERY_JOIN_HINT
from querymind.workflow import QueryWorkflow
from test_returns_investigation import BREAKDOWN_QUESTION, CATALOG, RANK_QUESTION
from test_query_workflow import QUESTION, REFERENCE_SQL


OWNER_TOKEN = "test-only-owner-token-for-api-integration"


class FixtureModel:
    def __init__(self):
        self.calls = 0

    def plan(self, *, question, context, feedback=None):
        self.calls += 1
        return QueryPlan(sql=REFERENCE_SQL)


@unittest.skipUnless(os.getenv("QUERYMIND_TEST_CHAT_DATABASE_URL") and os.getenv("QUERYMIND_TEST_DATABASE_URL"),
                     "Set the chat and reader test database URLs to run API integration tests.")
class ChatApiTests(unittest.TestCase):
    def setUp(self):
        self.store = ChatStore(os.environ["QUERYMIND_TEST_CHAT_DATABASE_URL"])
        self.session = ChatSession(self.store.create_session(SESSION_SECONDS), False)
        self.cookies = {SESSION_COOKIE: str(self.session.id)}
        self.model = FixtureModel()
        self.workflow = QueryWorkflow(self.model, PostgresExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"]))

    def test_guest_sessions_isolate_history_streams_and_owner_access(self):
        access = SessionAccess(self.store, owner_token=OWNER_TOKEN)
        app = build_app(self.store, self.workflow, access=access)
        app.include_router(data_preview_router(os.environ["QUERYMIND_TEST_DATABASE_URL"]))
        with TestClient(app) as owner, TestClient(app) as guest:
            self.assertEqual(guest.get("/api/chats").status_code, 401)
            for client in (owner, guest):
                started = client.post("/api/session", json={})
                self.assertEqual(started.status_code, 200, started.text)
                self.assertFalse(started.json()["is_owner"])
                self.assertIn("HttpOnly", started.headers["set-cookie"])
            chat = owner.post("/api/chats").json()
            path = f"/api/chats/{chat['id']}"
            headers = {"Idempotency-Key": "private-turn"}
            turn = owner.post(f"{path}/turns", json={"question": QUESTION}, headers=headers).json()
            stream = owner.get(turn["events_url"])
            self.assertIn("event: answer_ready", stream.text)
            self.assertEqual(stream.headers["Cache-Control"], "private, no-store")
            self.assertEqual(guest.get("/api/chats").json(), [])
            self.assertEqual(guest.get(path).status_code, 404)
            self.assertEqual(guest.post(f"{path}/turns", json={"question": QUESTION}, headers=headers).status_code, 404)
            self.assertEqual(guest.get(turn["events_url"]).status_code, 404)
            self.assertEqual(guest.get("/api/business-definitions").status_code, 200)
            self.assertTrue(guest.get("/api/data/orders/rows").json()["rows"])

            login = owner.post("/api/session/owner", json={"token": OWNER_TOKEN})
            self.assertTrue(login.json()["is_owner"])
            self.assertEqual(owner.get(path).status_code, 200)
            guest.cookies.set(OWNER_COOKIE, owner.cookies[OWNER_COOKIE])
            self.assertFalse(guest.post("/api/session", json={}).json()["is_owner"])

    def test_concurrent_guest_turns_share_quota_and_idempotent_replay_is_free(self):
        app = build_app(self.store, self.workflow, guest_turn_limit=1)
        headers = {"Idempotency-Key": "quota-turn"}
        with TestClient(app, cookies=self.cookies) as client:
            endpoints = [f"/api/chats/{client.post('/api/chats').json()['id']}/turns" for _ in range(2)]
            with ThreadPoolExecutor(2) as pool:
                responses = list(pool.map(
                    lambda path: client.post(path, json={"question": QUESTION}, headers=headers), endpoints,
                ))
            self.assertEqual(sorted(response.status_code for response in responses), [202, 429])
            index = next(index for index, response in enumerate(responses) if response.status_code == 202)
            accepted, blocked = responses[index], responses[1 - index]
            self.assertIn("Guest limit reached", blocked.json()["detail"])
            replayed = client.post(endpoints[index], json={"question": QUESTION}, headers=headers)
            self.assertEqual(replayed.status_code, 200, replayed.text)
            self.assertEqual(replayed.json(), accepted.json())
            self.assertEqual(client.get(endpoints[1 - index].removesuffix("/turns")).json()["turns"], [])
            self.assertIn("event: answer_ready", client.get(accepted.json()["events_url"]).text)
            self.assertEqual(self.model.calls, 1)

    def test_delete_chat_removes_content_and_preserves_guest_usage(self):
        app = build_app(self.store, self.workflow, guest_turn_limit=1)
        with TestClient(app, cookies=self.cookies) as client, TestClient(app) as other:
            self.assertEqual(other.post("/api/session", json={}).status_code, 200)
            chat = client.post("/api/chats").json()
            keep = client.post("/api/chats").json()
            path = f"/api/chats/{chat['id']}"
            headers = {"Idempotency-Key": "original"}
            turn = client.post(f"{path}/turns", json={"question": QUESTION}, headers=headers).json()
            self.assertIn("event: answer_ready", client.get(turn["events_url"]).text)

            self.assertEqual(other.delete(path).status_code, 404)
            self.assertEqual(client.get(path).status_code, 200)
            self.assertEqual(client.delete(path).status_code, 204)
            self.assertEqual(client.delete(path).status_code, 204)
            self.assertEqual(client.get(path).status_code, 404)
            self.assertEqual(client.get(turn["events_url"]).status_code, 404)
            self.assertEqual(client.post(f"{path}/turns", json={"question": QUESTION}, headers=headers).status_code, 404)
            self.assertEqual([row["id"] for row in client.get("/api/chats").json()], [keep["id"]])
            blocked = client.post(f"/api/chats/{keep['id']}/turns", json={"question": QUESTION}, headers=headers)
            self.assertEqual(blocked.status_code, 429)

            with self.store.connect() as connection:
                saved = connection.execute("""
                    SELECT c.title, t.question FROM chat.turns AS t
                    JOIN chat.conversations AS c ON c.id = t.conversation_id WHERE t.id = %s
                    """, (turn["turn_id"],)).fetchone()
                self.assertEqual(saved, {"title": "Deleted chat", "question": "Deleted"})
                event = connection.execute("SELECT 1 FROM chat.turn_events WHERE turn_id = %s",
                                           (turn["turn_id"],)).fetchone()
                self.assertIsNone(event)

    def test_history_and_reconnect_reuse_completed_turn(self):
        headers = {"Idempotency-Key": str(uuid4())}
        with TestClient(build_app(self.store, self.workflow), cookies=self.cookies) as client:
            chat = client.post("/api/chats").json()
            chat_path = f"/api/chats/{chat['id']}"
            endpoint = f"{chat_path}/turns"

            accepted = client.post(endpoint, json={"question": QUESTION}, headers=headers)
            self.assertEqual(accepted.status_code, 202)

            with ThreadPoolExecutor(4) as pool:
                retries = list(pool.map(
                    lambda _: client.post(endpoint, json={"question": QUESTION}, headers=headers), range(4)
                ))
            self.assertTrue(all(retry.status_code == 200 and retry.json() == accepted.json() for retry in retries))
            self.assertEqual(client.post(endpoint, json={"question": "Another question"}, headers=headers).status_code, 409)

            stream_path = accepted.json()["events_url"]
            stream = client.get(stream_path)
            self.assertTrue(stream.headers["content-type"].startswith("text/event-stream"))
            event_names = [line for line in stream.text.splitlines() if line.startswith("event:")]
            self.assertEqual(event_names, [
                "event: sql_generated", "event: validating", "event: running", "event: answer_ready",
            ])
            self.assertEqual(self.model.calls, 1)

        with TestClient(build_app(self.store, self.workflow), cookies=self.cookies) as client:
            resumed = client.get(stream_path, headers={"Last-Event-ID": "2"})
            self.assertIn("id: 3\nevent: running", resumed.text)
            self.assertIn("id: 4\nevent: answer_ready", resumed.text)
            self.assertNotIn("sql_generated", resumed.text)
            self.assertEqual(client.get(stream_path, headers={"Last-Event-ID": "4"}).status_code, 204)
            self.assertEqual(client.get(stream_path, params={"after": 5}).status_code, 400)
            self.assertIn(chat["id"], [row["id"] for row in client.get("/api/chats").json()])

            turns = client.get(chat_path).json()["turns"]
            self.assertEqual(len(turns), 1)
            self.assertEqual(turns[0]["status"], "completed")
            self.assertEqual(turns[0]["events"][-1]["data"]["result"]["rows"], [
                ["Bengaluru", "9098.00"], ["Hyderabad", "6497.00"], ["Pune", "4399.00"],
            ])
            self.assertEqual(self.model.calls, 1)

            chart_turn = client.post(endpoint, json={"question": "Show that as a bar chart."},
                                     headers={"Idempotency-Key": str(uuid4())})
            chart_stream = client.get(chart_turn.json()["events_url"])
            self.assertIn("event: chart_ready", chart_stream.text)
            self.assertNotIn("sql_generated", chart_stream.text)
            chart = client.get(chat_path).json()["turns"][-1]["events"][-1]["data"]["chart"]
            self.assertEqual(chart["kind"], "bar")
            self.assertEqual(chart["result"], turns[0]["events"][-1]["data"]["result"])
            self.assertEqual(self.model.calls, 1)

    def test_chart_followup_reuses_rows_without_model_or_analytics_calls(self):
        provider = GroqQueryModel("test-key")
        executor = PostgresExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"])
        replies = [
            {"choices": [{"message": {"tool_calls": [{
                "type": "function", "function": {"name": "get_metric_definition",
                                                 "arguments": '{"metric_id":"captured_payments"}'},
            }]}}], "usage": {"prompt_tokens": 10, "completion_tokens": 4}},
            {"choices": [{"message": {"content": json.dumps({"sql": REFERENCE_SQL, "clarification": ""})}}],
             "usage": {"prompt_tokens": 20, "completion_tokens": 5}},
        ]
        with (
            patch("querymind.model.urlopen", side_effect=[BytesIO(json.dumps(reply).encode()) for reply in replies]) as http,
            patch.object(executor, "execute", wraps=executor.execute) as execute,
            patch.object(executor, "load_catalog", wraps=executor.load_catalog) as catalog,
        ):
            workflow = QueryWorkflow(provider, executor, catalog, metric_tool=MetricDefinitionTool(provider, self.store))
            with TestClient(build_app(self.store, workflow), cookies=self.cookies) as client:
                chat_id = client.post("/api/chats").json()["id"]
                path = f"/api/chats/{chat_id}"
                for question, terminal in ((QUESTION, "answer_ready"), ("Show that as a bar chart.", "chart_ready")):
                    response = client.post(f"{path}/turns", json={"question": question},
                                           headers={"Idempotency-Key": str(uuid4())})
                    self.assertEqual(response.status_code, 202)
                    self.assertIn(f"event: {terminal}", client.get(response.json()["events_url"]).text)
                analysis, followup = [turn["events"][-1]["data"] for turn in client.get(path).json()["turns"]]

        self.assertEqual(followup["chart"]["result"], analysis["result"])
        self.assertEqual(http.call_count, 2)
        execute.assert_called_once()
        catalog.assert_called_once()
        self.assertEqual({key: analysis["performance"][key] for key in (
            "model_requests", "analytics_queries", "prompt_tokens", "completion_tokens",
        )}, {"model_requests": 2, "analytics_queries": 1, "prompt_tokens": 30, "completion_tokens": 9})
        counts = {key: value for key, value in followup["performance"].items() if key != "turn_ms"}
        self.assertTrue(all(value == 0 for value in counts.values()), counts)
        self.assertGreaterEqual(analysis["performance"]["turn_ms"], analysis["performance"]["analytics_database_ms"])

    def test_stream_repairs_delivery_address_join_before_execution(self):
        invalid = REFERENCE_SQL.replace("addresses.id = orders.delivery_address_id", "addresses.customer_id = orders.id")
        model = Mock()
        model.plan.side_effect = [QueryPlan(sql=invalid), QueryPlan(sql=REFERENCE_SQL)]
        executor = PostgresExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"])
        workflow = QueryWorkflow(model, executor, executor.load_catalog)
        with TestClient(build_app(self.store, workflow), cookies=self.cookies) as client:
            chat_id = client.post("/api/chats").json()["id"]
            chat_path = f"/api/chats/{chat_id}"
            accepted = client.post(f"{chat_path}/turns", json={"question": QUESTION},
                                   headers={"Idempotency-Key": str(uuid4())})
            self.assertEqual(accepted.status_code, 202)
            stream = client.get(accepted.json()["events_url"])
            events = [line.removeprefix("event: ") for line in stream.text.splitlines() if line.startswith("event: ")]
            self.assertEqual(events, ["sql_generated", "validating", "repairing", "sql_generated", "validating",
                                      "running", "answer_ready"])
            self.assertIn(DELIVERY_JOIN_HINT, stream.text)
            self.assertIn(DELIVERY_JOIN_HINT, model.plan.call_args.kwargs["feedback"])
            turn = client.get(chat_path).json()["turns"][0]
            self.assertEqual(turn["events"][-1]["data"]["result"]["rows"], [
                ["Bengaluru", "9098.00"], ["Hyderabad", "6497.00"], ["Pune", "4399.00"],
            ])
            trace = turn["events"][-1]["data"]["trace"]
            self.assertEqual(trace["attempt"], 2)
            self.assertEqual(trace["sql"], validate_sql(REFERENCE_SQL))

    def test_trace_keeps_the_original_definition_after_a_glossary_edit(self):
        model = Mock()
        model.plan.return_value = QueryPlan(sql=REFERENCE_SQL)
        executor = PostgresExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"])
        workflow = QueryWorkflow(model, executor, executor.load_catalog, metric_tool=MetricDefinitionTool(model, self.store))
        fields = {"name": "Trace captures", "meaning": "Money collected.", "calculation": "Sum captured payments.",
                  "grain": "Count each payment capture once.", "reporting_date": "Capture date.",
                  "related_tables": ["payments", "orders"]}
        app = build_app(self.store, workflow, access=SessionAccess(self.store, owner_token=OWNER_TOKEN))

        with TestClient(app, cookies=self.cookies) as client:
            self.assertEqual(client.post("/api/session/owner", json={"token": OWNER_TOKEN}).status_code, 200)
            created = client.post("/api/business-definitions", json=fields)
            self.assertEqual(created.status_code, 201, created.text)
            metric_id = created.json()["id"]
            model.complete.return_value = {"choices": [{"message": {"tool_calls": [{
                "type": "function", "function": {"name": "get_metric_definition",
                                                 "arguments": json.dumps({"metric_id": metric_id})},
            }]}}]}
            chat_id = client.post("/api/chats").json()["id"]
            accepted = client.post(f"/api/chats/{chat_id}/turns", json={"question": QUESTION},
                                   headers={"Idempotency-Key": str(uuid4())})
            self.assertEqual(accepted.status_code, 202)
            stream = client.get(accepted.json()["events_url"])
            self.assertIn("event: metric_selected", stream.text)
            self.assertIn("event: answer_ready", stream.text)
            updated = client.put(f"/api/business-definitions/{metric_id}", json={
                **fields, "calculation": "Sum wallet payments only.", "version": 1,
            })
            self.assertEqual(updated.status_code, 200, updated.text)
            self.assertEqual(updated.json()["version"], 2)
            events = client.get(f"/api/chats/{chat_id}").json()["turns"][0]["events"]

        self.assertEqual(events[0]["kind"], "metric_selected")
        self.assertEqual(events[0]["data"], {"id": metric_id, "name": fields["name"], "version": 1})
        trace = events[-1]["data"]["trace"]
        self.assertEqual(trace["sql"], validate_sql(REFERENCE_SQL))
        self.assertEqual(trace["metric"], created.json())
        self.assertEqual(trace["tables"], ["addresses", "order_items", "orders", "payments", "products"])
        self.assertIn("Count each payment capture once", model.plan.call_args.kwargs["context"])
        model.complete.assert_called_once()

    def test_performance_clarification_restores_scope_from_chat_history(self):
        question = "Which delivery city performed better in October 2025, Hyderabad or Pune?"
        model = Mock()
        model.plan.return_value = QueryPlan(sql="""
            SELECT a.city, count(*) FROM marketplace.orders o
            JOIN marketplace.addresses a ON a.id = o.delivery_address_id
            WHERE o.status = 'delivered' AND a.city IN ('Hyderabad', 'Pune')
              AND o.ordered_at >= DATE '2025-10-01' AND o.ordered_at < DATE '2025-11-01'
            GROUP BY a.city ORDER BY a.city
        """)
        executor = PostgresExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"])
        workflow = QueryWorkflow(model, executor, executor.load_catalog)

        def send(client, path, text):
            response = client.post(f"{path}/turns", json={"question": text}, headers={"Idempotency-Key": str(uuid4())})
            self.assertEqual(response.status_code, 202)
            return client.get(response.json()["events_url"]).text

        with TestClient(build_app(self.store, workflow), cookies=self.cookies) as client:
            chat_id = client.post("/api/chats").json()["id"]
            chat_path = f"/api/chats/{chat_id}"
            for text in (question, "You decide."):
                stream = send(client, chat_path, text)
                self.assertIn("event: clarification", stream)
                self.assertNotIn("event: sql_generated", stream)
            model.plan.assert_not_called()

        with TestClient(build_app(ChatStore(self.store.dsn), workflow), cookies=self.cookies) as client:
            stream = send(client, chat_path, "Use delivered order count.")
            self.assertIn("event: answer_ready", stream)
            turn = client.get(chat_path).json()["turns"][-1]
            self.assertEqual(turn["events"][-1]["data"]["result"]["rows"], [["Hyderabad", 7], ["Pune", 7]])

        model.plan.assert_called_once()
        self.assertEqual(model.plan.call_args.kwargs["question"],
                         f"Original question: {question}\nMetric clarification: Use delivered order count.")

    def test_returns_investigation_preserves_scope_through_a_tie_and_reopen(self):
        model, executor = Mock(), Mock()
        executor.execute.side_effect = [
            QueryResult(("city", "order_return_rate_pct"), (("Guwahati", "14.40"), ("Lucknow", "14.40"))),
            QueryResult(("category", "returned_units"), (("Apparel", 15),)),
        ]
        workflow = QueryWorkflow(model, executor, lambda: CATALOG)

        def send(client, path, question):
            response = client.post(f"{path}/turns", json={"question": question}, headers={"Idempotency-Key": str(uuid4())})
            self.assertEqual(response.status_code, 202)
            return client.get(response.json()["events_url"]).text

        with TestClient(build_app(self.store, workflow), cookies=self.cookies) as client:
            chat_id = client.post("/api/chats").json()["id"]
            path = f"/api/chats/{chat_id}"
            self.assertIn("event: answer_ready", send(client, path, RANK_QUESTION))
            tie = send(client, path, BREAKDOWN_QUESTION)
            self.assertIn("event: clarification", tie)
            self.assertIn("Guwahati or Lucknow", tie)
            self.assertEqual(executor.execute.call_count, 1)

        with TestClient(build_app(ChatStore(self.store.dsn), workflow), cookies=self.cookies) as client:
            self.assertIn("event: answer_ready", send(client, path, "Use Lucknow."))
            data = client.get(path).json()["turns"][-1]["events"][-1]["data"]
        self.assertEqual(data["return_investigation"], {
            "start": "2026-03-01", "end": "2026-04-01", "cities": ["Lucknow"], "awaiting_city": False,
        })
        clauses = data["trace"]["clauses"]
        self.assertIn("a.city = 'Lucknow'", [clause["sql"] for clause in clauses])
        self.assertEqual(sum(clause["date"] for clause in clauses), 2)
        model.plan.assert_not_called()

    def test_processing_continues_without_an_event_listener(self):
        submitted = Event()

        class SignallingModel(FixtureModel):
            def plan(self, **kwargs):
                submitted.set()
                return super().plan(**kwargs)

        model = SignallingModel()
        workflow = QueryWorkflow(model, PostgresExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"]))
        with TestClient(build_app(self.store, workflow), cookies=self.cookies) as client:
            chat = client.post("/api/chats").json()
            accepted = client.post(f"/api/chats/{chat['id']}/turns", json={"question": QUESTION},
                                   headers={"Idempotency-Key": str(uuid4())})
            self.assertEqual(accepted.status_code, 202)
            self.assertTrue(submitted.wait(timeout=5))
        self.assertEqual(model.calls, 1)

    def test_expired_running_turn_becomes_failed_without_rerunning(self):
        chat = self.store.create_conversation(self.session)
        turn_id, _ = self.store.submit_turn(chat["id"], QUESTION, str(uuid4()), self.session, 10)
        self.assertEqual(self.store.claim_next_turn()["id"], turn_id)
        with psycopg.connect(self.store.dsn) as connection:
            connection.execute("""
                UPDATE chat.turns SET lease_until = clock_timestamp() - INTERVAL '1 second' WHERE id = %s
                """, (turn_id,))
        self.assertIsNone(self.store.claim_next_turn())
        batch = self.store.read_events(turn_id, 0, self.session)
        self.assertEqual(batch.status, "failed")
        self.assertEqual([event["kind"] for event in batch.events], ["error"])

    def test_live_sse_disconnect_during_execution_does_not_duplicate_query(self):
        executing = Event()
        release_query = Event()

        class PausedExecutor(PostgresExecutor):
            calls = 0

            def execute(self, sql):
                self.calls += 1
                executing.set()
                if not release_query.wait(timeout=10):
                    raise TimeoutError("The test did not release the pending query.")
                return super().execute(sql)

        executor = PausedExecutor(os.environ["QUERYMIND_TEST_DATABASE_URL"])
        workflow = QueryWorkflow(self.model, executor)
        server = uvicorn.Server(uvicorn.Config(
            build_app(self.store, workflow), log_level="error", timeout_graceful_shutdown=5,
        ))

        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]
            thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
            thread.start()
            try:
                cookie = {"Cookie": f"{SESSION_COOKIE}={self.session.id}"}
                with closing(HTTPConnection("127.0.0.1", port, timeout=8)) as client:
                    client.request("POST", "/api/chats", headers=cookie)
                    chat = json.loads(client.getresponse().read())
                    path = f"/api/chats/{chat['id']}"
                    body = json.dumps({"question": QUESTION})
                    headers = {**cookie, "Content-Type": "application/json", "Idempotency-Key": str(uuid4())}
                    client.request("POST", f"{path}/turns", body=body, headers=headers)
                    response = client.getresponse()
                    self.assertEqual(response.status, 202)
                    turn = json.loads(response.read())

                    with closing(HTTPConnection("127.0.0.1", port, timeout=8)) as stream:
                        stream.request("GET", turn["events_url"], headers=cookie)
                        with closing(stream.getresponse()) as response:
                            self.assertEqual(response.readline(), b"id: 1\n")
                            self.assertEqual(response.readline(), b"event: sql_generated\n")
                            self.assertTrue(executing.wait(timeout=5))

                    client.request("GET", path, headers=cookie)
                    snapshot = json.loads(client.getresponse().read())
                    self.assertEqual(snapshot["turns"][0]["status"], "running")
                    client.request("POST", f"{path}/turns", body=body, headers=headers)
                    duplicate = client.getresponse()
                    self.assertEqual(duplicate.status, 200)
                    self.assertEqual(json.loads(duplicate.read()), turn)

                    release_query.set()
                    client.request("GET", turn["events_url"], headers={**cookie, "Last-Event-ID": "1"})
                    replay = client.getresponse().read()
                    self.assertTrue(replay.startswith(b"id: 2\nevent: validating\n"))
                    self.assertIn(b"id: 4\nevent: answer_ready\n", replay)

                    client.request("POST", f"{path}/turns", body=json.dumps({"question": "Show that as a bar chart"}),
                                   headers={**headers, "Idempotency-Key": str(uuid4())})
                    chart = json.loads(client.getresponse().read())
                    client.request("GET", chart["events_url"], headers=cookie)
                    self.assertIn(b"event: chart_ready\n", client.getresponse().read())
                    self.assertEqual(executor.calls, 1)
                    self.assertEqual(self.model.calls, 1)
            finally:
                release_query.set()
                server.should_exit = True
                thread.join(timeout=8)
