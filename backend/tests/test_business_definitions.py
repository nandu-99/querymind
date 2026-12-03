import json
import os
import unittest
from unittest.mock import Mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from querymind.business_definitions import business_definitions_router
from querymind.chat.store import ChatStore
from querymind.database import QueryExecutionError
from querymind.metric_tool import MetricDefinitionTool
from querymind.model import ModelError
from querymind.sessions import SessionAccess

PATH = "/api/business-definitions"


@unittest.skipUnless(os.getenv("QUERYMIND_TEST_CHAT_DATABASE_URL"), "Set the chat test database URL.")
class BusinessDefinitionTests(unittest.TestCase):
    def test_metric_tool_validates_arguments_and_available_tables(self):
        model = Mock()
        tool = MetricDefinitionTool(model, ChatStore(os.environ["QUERYMIND_TEST_CHAT_DATABASE_URL"]))
        tables = {"orders", "payments"}

        def select(arguments):
            model.complete.return_value = {"choices": [{"message": {"tool_calls": [{
                "type": "function", "function": {"name": "get_metric_definition", "arguments": json.dumps(arguments)},
            }]}}]}

        select({"metric_id": "captured_payments"})
        definition = tool.resolve("Show captured payments", tables)
        self.assertEqual(definition.id, "captured_payments")
        self.assertIn("payments.captured_at", definition.reporting_date)
        request = model.complete.call_args.args[0]
        self.assertEqual(request["tools"][0]["function"]["parameters"]["required"], ["metric_id"])
        self.assertNotIn("split_shipment_orders", request["messages"][0]["content"])

        select({"metric_id": "on_time_delivery_rate"})
        with self.assertRaisesRegex(QueryExecutionError, "could not find"):
            tool.resolve("Use an unavailable metric", tables)
        select({"metric_id": "made_up_metric"})
        with self.assertRaisesRegex(QueryExecutionError, "could not find"):
            tool.resolve("Use an unknown metric", tables)
        select({"metric_id": "captured_payments", "extra": "ignored"})
        with self.assertRaisesRegex(ModelError, "invalid metric tool call"):
            tool.resolve("Show captures", tables)

        model.complete.return_value = {"choices": [{"message": {"content": ""}}]}
        self.assertIsNone(tool.resolve("How many addresses are in Pune?", tables))

    def test_seed_create_edit_and_conflict_use_persisted_definitions(self):
        dsn = os.environ["QUERYMIND_TEST_CHAT_DATABASE_URL"]
        app = FastAPI()
        store = ChatStore(dsn)
        token = "test-only-owner-token-for-glossary"
        access = SessionAccess(store, owner_token=token)
        app.include_router(access.router())
        app.include_router(business_definitions_router(store, access))
        fields = {
            "name": "Wallet captures", "meaning": "Money collected through wallets.",
            "calculation": "Sum captured wallet payments.", "grain": "Count one row per payment capture.",
            "reporting_date": "payments.captured_at", "related_tables": ["payments", "orders"],
        }
        with TestClient(app) as client:
            response = client.get(PATH)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue({"captured_payments", "split_shipment_orders", "on_time_delivery_rate", "net_collected_payments"}
                            <= {definition["id"] for definition in response.json()})
            self.assertEqual(client.post(PATH, json=fields).status_code, 403)
            self.assertEqual(client.post("/api/session", json={}).status_code, 200)
            self.assertEqual(client.post(PATH, json=fields).status_code, 403)
            self.assertEqual(client.put(f"{PATH}/captured_payments", json={**fields, "version": 1}).status_code, 403)
            self.assertEqual(client.post("/api/session/owner", json={"token": "wrong"}).status_code, 403)
            self.assertTrue(client.post("/api/session/owner", json={"token": token}).json()["is_owner"])
            response = client.post(PATH, json=fields)
            self.assertEqual(response.status_code, 201, response.text)
            created = response.json()
            self.assertEqual(created["version"], 1)
            model = Mock()
            model.complete.return_value = {"choices": [{"message": {"tool_calls": [{
                "type": "function", "function": {"name": "get_metric_definition",
                                                 "arguments": json.dumps({"metric_id": created["id"]})},
            }]}}]}
            tool = MetricDefinitionTool(model, ChatStore(dsn))
            initial_definition = tool.resolve("Use the wallet captures metric", {"orders", "payments"})
            self.assertEqual(initial_definition.version, 1)
            self.assertEqual(client.post(PATH, json={**fields, "name": "wallet CAPTURES"}).status_code, 409)
            self.assertEqual(client.post(PATH, json={**fields, "related_tables": ["unknown"]}).status_code, 422)

            path = f"{PATH}/{created['id']}"
            change = {**fields, "name": "Wallet collections", "reporting_date": "Capture date in Asia/Kolkata", "version": 1}
            response = client.put(path, json=change)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["version"], 2)
            self.assertEqual(client.put(path, json=change).status_code, 409)
            updated_definition = tool.resolve("Use the wallet collections metric", {"orders", "payments"})
            self.assertEqual(updated_definition.version, 2)
            self.assertEqual(updated_definition.reporting_date, "Capture date in Asia/Kolkata")

        reloaded = FastAPI()
        reloaded.include_router(business_definitions_router(store, access))
        with TestClient(reloaded) as client:
            saved = next(definition for definition in client.get(PATH).json() if definition["id"] == created["id"])
            self.assertEqual(saved["name"], "Wallet collections")
            self.assertEqual(saved["reporting_date"], "Capture date in Asia/Kolkata")
