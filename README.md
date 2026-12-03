# QueryMind

QueryMind is a conversational analytics project for a synthetic Indian e-commerce marketplace. The analyst turns English questions into PostgreSQL queries and streams progress and results to a React chat interface.

## Dataset

A full snapshot contains **100,000 orders across 12 delivery cities**, with 11 related tables for customers, addresses, products, orders, items, payments, shipments, returns, and refunds. Order timestamps span January 2025 through June 2026 in India Standard Time.

The generator models repeat shoppers, multiple delivery addresses, failed payment attempts, split payments, and partial shipments and returns. A seed reproduces the same snapshot. Use seeds `1729` and `2718` to compare the same queries on different data.

## Run the chat app

Apply the chat migrations once to your local chat database. You can use the fixture database created below. If migrations 003 and 005 are already installed, apply only 006 and 007.

```sh
psql -X -d querymind_fixture -v ON_ERROR_STOP=1 --single-transaction \
  -f backend/db/migrations/003_chat.sql \
  -f backend/db/migrations/005_business_definitions.sql \
  -f backend/db/migrations/006_sessions.sql \
  -f backend/db/migrations/007_delete_chats.sql
```

Set `QUERYMIND_CHAT_DATABASE_URL` in `backend/.env` to the `querymind_chat` role's connection string. For a password-based connection, set the role password in psql with `\password querymind_chat`. Keep the analytics connection on the separate `querymind_reader` role.

Start the API and Vite in separate terminals from the project root.

```sh
cd backend
uv sync --locked
uv run --locked --no-sync --env-file .env uvicorn querymind.api:create_app --factory --host 127.0.0.1 --port 8000
```

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [localhost:5173](http://localhost:5173) and choose the Electronics question. The chat shows the generated SQL, progress, and the result table. Refresh or reopen the chat from the sidebar to see its saved turns.

The API stores each turn before returning its SSE URL. A worker claims the turn in PostgreSQL and persists events in order. Disconnecting the browser leaves the worker running. Reconnecting with an event ID replays missed progress, and retries with the same idempotency key reuse the original turn.

## Guest sessions and owner access

Chat history and SSE are scoped to the browser session. The sidebar lets you delete your own chats. Deleted turns still count toward the guest limit. Guests can submit up to 10 turns per rolling 24 hours by default. Set `QUERYMIND_GUEST_TURN_LIMIT` to change it. Retrying the same submission reuses its existing turn.

Guests can browse the business definitions. To add or edit them, generate a private token with `openssl rand -hex 32`, save it as `QUERYMIND_OWNER_TOKEN` in `backend/.env`, and restart the API. Then open **Data → Business definitions → Owner access** and enter the token. Existing answers keep their saved definition versions.

## Inspect the data and calculations

Open **Data → Schema** to inspect table relationships. In **Data preview**, sort or filter live rows and check both the table's exact total row count and the number matching the filter. For example, filter `payments.order_id` to `1` in the small fixture to see two captured payments totaling ₹2,000.

Use **Business definitions** to inspect metric formulas, reporting dates, and related tables. Migration 005 seeds four definitions. In chat, ask **“Using Captured payments, how much did customers pay for whole orders containing Electronics, by delivery city?”** Groq can look up that definition before planning the SQL.

On a completed answer, open **How this was calculated** to see the executed SQL, source tables, filters, and metric version. Saved answers retain their original definition when the glossary is edited.

## Try a follow-up and chart

With the full `1729` marketplace snapshot connected, start a new chat and send these questions in order.

1. **“Which delivery city had the highest order return rate for March 2026?”** Guwahati leads at **14.40%**.
2. **“Which product categories contributed the most returned units there?”** QueryMind retains the city and the March order window. Apparel leads with **6 returned units**. If cities tie, pick one of the suggested cities.
3. **“Show that as a bar chart.”** QueryMind charts the saved result rows without another model request or analytics query.

The guided investigation uses validated PostgreSQL queries and runs without Groq. For a model-backed clarification, ask **“Which delivery city performed better in March 2026, Kochi or New Delhi?”** Then reply **“On-time delivery rate.”** The reply uses the original cities and date range, even after reopening the conversation.

## Ask from the command line

Use the fixture below or an existing marketplace snapshot. Apply the [read-only role migration](backend/db/migrations/002_query_reader.sql) to the database you want to query. For a local password-based connection, set the role password from psql with `\password querymind_reader`.

In `backend/.env`, set `GROQ_API_KEY` and `QUERYMIND_DATABASE_URL`. A local fixture connection can use `postgresql://querymind_reader:password@127.0.0.1:5432/querymind_fixture`. URL-encode special characters in the password.

```sh
cd backend
uv sync --locked
uv run --locked --no-sync --env-file .env python -m querymind \
  "How much did customers pay for orders containing electronics, by delivery city?"
```

The CLI retrieves schema and business rules and asks Groq for a structured SQL plan or a clarification. It prints the proposal before validation. Approved queries use the read-only role with a five-second statement timeout and a 100-row result cap. Known join or aggregation mistakes and eligible database errors get one repair attempt.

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

Set `QUERYMIND_TEST_DATABASE_URL` to the fixture's reader connection to include the PostgreSQL query tests. The tests exercise the workflow with model doubles and use zero Groq quota.

To include the chat API and SSE integration tests, also set `QUERYMIND_TEST_CHAT_DATABASE_URL` to the fixture's chat connection after applying the chat migrations above.
