# QueryMind

QueryMind is a conversational analytics app for a synthetic Indian e-commerce marketplace. Ask a question in English, watch the SQL run, and trace the answer back to the source data. The full demo has **100,000 orders, 11 related tables, and 12 delivery cities**.

## Demo

Open the [landing page](http://localhost:5173/) to explore the interactive sample. For this live walkthrough, connect the analytics database to snapshot `1729` and choose **Open workspace**.

The [user walkthrough](http://localhost:5173/how-it-works) shows the returns investigation in screenshots. The [system design article](http://localhost:5173/system-design) covers the data model, SQL execution, and how chat reconnects.

1. Ask **“Which delivery city had the highest order return rate for March 2026?”** The result is **Guwahati at 14.40%**.
2. Ask **“Which product categories contributed the most returned units there?”** QueryMind carries the city and date range into the follow-up. **Apparel leads with 6 returned units**.
3. Open **How this was calculated** to inspect the executed SQL, filters, and source tables. Follow a source-table link to **Data preview**, where you can filter live rows and see the matching and total row counts.
4. Ask **“Show that as a bar chart.”** The chart uses the saved breakdown. The guided investigation and chart make zero Groq calls.

To demonstrate live text-to-SQL, start a new chat and ask **“Using Captured payments, how much did customers pay for whole orders containing Electronics, by delivery city?”** The trace shows model usage and, when the glossary tool selects a definition, the metric version used. The [reference SQL](backend/db/reference/electronics_payments_by_city.sql) shows how to qualify orders without counting split payments twice.

To demonstrate clarification, ask **“Which delivery city performed better in March 2026, Kochi or New Delhi?”** Then reply **“On-time delivery rate.”** The follow-up retains both cities and the date range.

## Run locally

Use PostgreSQL, Python 3.12 with `uv`, and Node.js 22. You can use the fixture below or connect an existing full marketplace snapshot.

### Verify with the 24-order fixture

For a quick check, use the deterministic 24-order fixture. Run these commands from the project root.

```sh
createdb querymind_fixture
psql -X -d querymind_fixture -v ON_ERROR_STOP=1 --single-transaction \
  -f backend/db/migrations/001_marketplace.sql \
  -f backend/db/seeds/001_demo_marketplace.sql \
  -f backend/db/migrations/002_query_reader.sql
sh backend/db/verify/task_1.sh -d querymind_fixture
```

The [Electronics payments reference query](backend/db/reference/electronics_payments_by_city.sql) returns **₹9,098 for Bengaluru, ₹6,497 for Hyderabad, and ₹4,399 for Pune** on that fixture. It qualifies each order through its item lines and sums each captured payment once. Other [reference queries](backend/db/reference/) cover split payments, shipments, and returns.

### Start the API and frontend

Apply the chat migrations once to your local chat database. You can use the fixture database above. Apply any missing migrations in order when upgrading an existing chat database.

```sh
psql -X -d querymind_fixture -v ON_ERROR_STOP=1 --single-transaction \
  -f backend/db/migrations/003_chat.sql \
  -f backend/db/migrations/005_business_definitions.sql \
  -f backend/db/migrations/006_sessions.sql \
  -f backend/db/migrations/007_delete_chats.sql
```

Set `GROQ_API_KEY` and both database connections in `backend/.env`. Point `QUERYMIND_CHAT_DATABASE_URL` to the `querymind_chat` role's connection string. For a password-based connection, set the role password in psql with `\password querymind_chat`. Use the separate `querymind_reader` role for `QUERYMIND_DATABASE_URL`.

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

Open the [landing page](http://localhost:5173/) and choose **Open workspace**, or go directly to [chat](http://localhost:5173/chat). Choose the Electronics question. The chat shows the generated SQL, progress, and the result table. Refresh or reopen the chat from the sidebar to see its saved turns.

The API stores each turn before returning its SSE URL. A worker claims the turn in PostgreSQL and persists events in order. Disconnecting the browser leaves the worker running. Reconnecting with an event ID replays missed progress, and retries with the same idempotency key reuse the original turn.

## Guest sessions and owner access

Chat history and SSE are scoped to the browser session. The sidebar lets you delete your own chats. Deleted turns still count toward the guest limit. Guests can submit up to 10 turns per rolling 24 hours by default. Set `QUERYMIND_GUEST_TURN_LIMIT` to change it. Retrying the same submission reuses its existing turn.

Guests can browse the business definitions. To add or edit them, generate a private token with `openssl rand -hex 32`, save it as `QUERYMIND_OWNER_TOKEN` in `backend/.env`, and restart the API. Then open **Data → Business definitions → Owner access** and enter the token. Existing answers keep their saved definition versions.

## Inspect the data and calculations

Open **Data → Schema** to inspect table relationships. In **Data preview**, sort or filter live rows and check both the table's exact total row count and the number matching the filter. For example, filter `payments.order_id` to `1` in the small fixture to see two captured payments totaling ₹2,000.

Use **Business definitions** to inspect metric formulas, reporting dates, and related tables. Migration 005 seeds four definitions. In chat, ask **“Using Captured payments, how much did customers pay for whole orders containing Electronics, by delivery city?”** Groq can look up that definition before planning the SQL.

On a completed answer, open **How this was calculated** to see the executed SQL, source tables, filters, and metric version. Saved answers retain their original definition when the glossary is edited.

## Ask from the command line

Use the fixture below or an existing marketplace snapshot. The fixture setup above applies the [read-only role migration](backend/db/migrations/002_query_reader.sql). For a local password-based connection, set the role password from psql with `\password querymind_reader`.

In `backend/.env`, set `GROQ_API_KEY` and `QUERYMIND_DATABASE_URL`. A local fixture connection can use `postgresql://querymind_reader:password@127.0.0.1:5432/querymind_fixture`. URL-encode special characters in the password.

```sh
cd backend
uv sync --locked
uv run --locked --no-sync --env-file .env python -m querymind \
  "How much did customers pay for orders containing electronics, by delivery city?"
```

The CLI retrieves schema and business rules and asks Groq for a structured SQL plan or a clarification. It prints the proposal before validation. Approved queries use the read-only role with a five-second statement timeout and a 100-row result cap. Known join or aggregation mistakes and eligible database errors get one repair attempt.

## How it works

```mermaid
flowchart LR
    Browser["React chat"] -->|"Submit a turn"| API["FastAPI"]
    API -->|"Queue turn"| Chat[("PostgreSQL chat state")]
    Chat -->|"Claim turn"| Worker["Query worker"]
    Worker <-->|"Schema context and SQL proposal"| Groq["Groq"]
    Worker -->|"Validate SQL and execute read-only"| Data[("PostgreSQL marketplace")]
    Worker -->|"Save events and results"| Chat
    Chat -->|"Replay events"| API
    API -->|"Stream over SSE"| Browser
```

- **Chat and SSE.** FastAPI checks the browser session and stores each turn in a PostgreSQL queue. An idempotency key lets retries reuse the original turn. A worker persists progress and results, so an SSE reconnect can replay events while work continues.
- **SQL execution.** The workflow retrieves schema and business context, then asks Groq for SQL or a clarification. QueryMind checks the SQL with a parser and business rules and can make one repair attempt for eligible errors. Approved queries use a read-only role, a five-second statement timeout, and a 100-row result limit.
- **Traceability.** Each answer stores its executed SQL, source tables, filters, metric version, and performance counters. The UI shows result tables and on-demand bar or line charts. Charts reuse the saved rows and make zero Groq calls.
- **Data and history.** The data workspace includes a schema diagram, searchable business definitions, and a sortable, filterable live preview with exact row counts. Browser sessions scope chat history and SSE access. Users can delete their chats from the sidebar.

## Tests and evaluation

Run lint, backend unit tests, and the frontend build from the repository root. CI runs these checks with model doubles and uses zero Groq quota.

```sh
uvx --from ruff==0.3.4 ruff check backend
(cd backend && uv sync --locked && uv run --locked --no-sync python -m unittest discover -s tests -v)
(cd frontend && npm ci && npm run build)
```

For PostgreSQL integration tests, use a dedicated copy of the [24-order fixture](backend/db/seeds/001_demo_marketplace.sql) with migrations 001, 002, 003, 005, 006, and 007. Apply the seed after migration 001. Set `QUERYMIND_TEST_DATABASE_URL` to its reader connection and `QUERYMIND_TEST_CHAT_DATABASE_URL` to its chat connection before running the same test command. The fulfilment integration test uses a separate empty database with migrations 001, 002, and 004 and its owner DSN in `QUERYMIND_TEST_FULFILMENT_DATABASE_URL`.

### Benchmark results

The latest saved evaluation used `openai/gpt-oss-20b` on two reproducible snapshots. Answerable queries are scored by matching returned rows to independent reference SQL, including duplicate row counts. Clarifications are scored separately.

| Suite | Exact SQL results | Correct clarification decisions |
| --- | ---: | ---: |
| Original held-out questions | 86/108 (79.6%) | 12/12 |
| Fresh reliability questions | 14/16 (87.5%) | 4/4 |

The [benchmark report](backend/evaluation/results/milestone_4.md) includes timing, token usage, and examples of wrong results. The [previous comparison](backend/evaluation/results/milestone_3.md) records the earlier workflow results.

### Reproduce the current chat benchmark

With both full snapshots available, run the reference checks first. These checks spend no Groq quota.

```sh
cd backend
for suite in benchmark reliability on_time; do
  uv run --env-file .env python -m querymind.benchmark --suite "$suite" --reference-only
done
```

For a live run, add the chat glossary and write new checkpoints to `evaluation/runs/`. The runner uses `QUERYMIND_DATABASE_URL` to derive both snapshot connections. Set `QUERYMIND_SNAPSHOT_1729_URL` and `QUERYMIND_SNAPSHOT_2718_URL` if they require different connection settings.

```sh
export QUERYMIND_MODEL=openai/gpt-oss-20b
for suite in benchmark reliability on_time; do
  uv run --env-file .env python -m querymind.benchmark --suite "$suite" \
    --variant querymind --with-glossary --reasoning-effort low \
    --output "evaluation/runs/chat_${suite}.json"
done
```

The live suite uses Groq quota. Reuse the same output path to resume a run with identical settings. The repository keeps the original JSON checkpoints as evaluation evidence.

## Public demo status

The app runs locally. Public hosting and a deployment-wide Groq usage budget remain before sharing a public reviewer link.
