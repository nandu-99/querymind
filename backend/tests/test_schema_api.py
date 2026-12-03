import os
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from querymind.data_preview import data_preview_router
from querymind.schema import schema_router


@unittest.skipUnless(os.getenv("QUERYMIND_TEST_DATABASE_URL"), "Set the reader test database URL.")
class SchemaApiTests(unittest.TestCase):
    def test_catalog_reports_real_columns_and_ordered_composite_key_pairs(self):
        app = FastAPI()
        app.include_router(schema_router(os.environ["QUERYMIND_TEST_DATABASE_URL"]))
        with TestClient(app) as client:
            response = client.get("/api/schema")

        self.assertEqual(response.status_code, 200, response.text)
        schema = response.json()
        tables = {table["name"]: table for table in schema["tables"]}
        self.assertEqual(schema["name"], "marketplace")
        self.assertEqual(set(tables), {"customers", "addresses", "products", "orders", "order_items", "payments"})
        self.assertEqual(tables["order_items"]["primary_key"], ["order_id", "line_number"])
        self.assertIn(["customer_id", "id"], tables["addresses"]["unique_keys"])
        self.assertIn({"name": "amount_inr", "data_type": "numeric(12,2)", "nullable": False},
                      tables["payments"]["columns"])
        self.assertTrue(any("Captured payments" in definition for definition in tables["payments"]["definitions"]))
        self.assertEqual(len(schema["relationships"]), 6)
        delivery = next(key for key in schema["relationships"]
                        if key["source_table"] == "orders" and key["target_table"] == "addresses")
        self.assertEqual(delivery["columns"], [
            {"source": "customer_id", "target": "customer_id"},
            {"source": "delivery_address_id", "target": "id"},
        ])

    def test_preview_pages_orders_and_filters_real_rows(self):
        app = FastAPI()
        app.include_router(data_preview_router(os.environ["QUERYMIND_TEST_DATABASE_URL"]))
        with TestClient(app) as client:
            def rows(table, **params):
                response = client.get(f"/api/data/{table}/rows", params=params)
                self.assertEqual(response.status_code, 200, response.text)
                body = response.json()
                return body, [dict(zip(body["columns"], row, strict=True)) for row in body["rows"]]

            first, first_rows = rows("order_items", page_size=2)
            second, second_rows = rows("order_items", page=2, page_size=2)
            self.assertTrue(first["has_more"])
            self.assertEqual(first["total_rows"], first["matching_rows"])
            self.assertEqual(first["total_rows"], second["total_rows"])
            self.assertEqual([(row["order_id"], row["line_number"]) for row in first_rows + second_rows],
                             [(1, 1), (1, 2), (1, 3), (2, 1)])

            payment_page, payments = rows("payments", filter_column="order_id", filter_value="1",
                                          sort="amount_inr", direction="desc")
            self.assertFalse(payment_page["has_more"])
            self.assertEqual(payment_page["matching_rows"], 2)
            self.assertGreater(payment_page["total_rows"], payment_page["matching_rows"])
            self.assertEqual([row["amount_inr"] for row in payments], ["1200.00", "800.00"])
            self.assertEqual([row["status"] for row in payments], ["captured", "captured"])

            _, addresses = rows("addresses", filter_column="city", filter_value="pUn")
            self.assertEqual({row["city"] for row in addresses}, {"Pune"})
            empty, _ = rows("addresses", filter_column="city", filter_value="%")
            self.assertEqual(empty["rows"], [])
            self.assertEqual(empty["matching_rows"], 0)
            self.assertGreater(empty["total_rows"], 0)
            self.assertFalse(empty["has_more"])

            last, _ = rows("orders", page=2, page_size=12)
            self.assertEqual(last["total_rows"], 24)
            self.assertFalse(last["has_more"])

            for table in ("pg_class", "shipments"):
                self.assertEqual(client.get(f"/api/data/{table}/rows").status_code, 404)
            for invalid in ({"page_size": 101}, {"sort": "unknown"}, {"filter_column": "unknown", "filter_value": "1"},
                            {"filter_column": "order_id", "filter_value": "abc"}, {"filter_value": "1"}):
                with self.subTest(invalid=invalid):
                    self.assertEqual(client.get("/api/data/payments/rows", params=invalid).status_code, 422)
