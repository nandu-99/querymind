# QueryMind

QueryMind is a conversational analytics project for a synthetic Indian e-commerce marketplace. This first milestone establishes the PostgreSQL dataset and reference queries used to verify business answers.

## Dataset

A full snapshot contains **100,000 orders across 12 delivery cities**, with 11 related tables for customers, addresses, products, orders, items, payments, shipments, returns, and refunds. Order timestamps span January 2025 through June 2026 in India Standard Time.

The generator models repeat shoppers, multiple delivery addresses, failed payment attempts, split payments, and partial shipments and returns. A seed reproduces the same snapshot. Use seeds `1729` and `2718` to compare the same queries on different data.

## Verify the data

For a quick check, use the deterministic 24-order fixture. Run these commands from the project root.

```sh
createdb querymind_fixture
psql -X -d querymind_fixture -v ON_ERROR_STOP=1 --single-transaction \
  -f backend/db/migrations/001_marketplace.sql \
  -f backend/db/seeds/001_demo_marketplace.sql
sh backend/db/verify/task_1.sh -d querymind_fixture
```

The [Electronics payments reference query](backend/db/reference/electronics_payments_by_city.sql) returns **₹9,098 for Bengaluru, ₹6,497 for Hyderabad, and ₹4,399 for Pune** on that fixture. It qualifies each order through its item lines and sums each captured payment once. Other [reference queries](backend/db/reference/) cover split payments, shipments, and returns.

From `backend/`, install the Python dependencies with `uv sync --locked` and run `uv run --locked --no-sync python -m unittest discover -s tests -v`. To also run the PostgreSQL fulfilment test, apply migrations 001, 002, and 004 to a separate empty database and set `QUERYMIND_TEST_FULFILMENT_DATABASE_URL` to its owner connection string.
