# QueryMind

QueryMind is an AI data analyst for a synthetic Indian e-commerce marketplace. Ask a question in plain English, watch the SQL run, and inspect the data behind the answer. The full dataset has **100,000 orders across 11 related tables and 12 delivery cities**.

[Live demo](https://querymind-analytics.vercel.app/) · [Open chat](https://querymind-analytics.vercel.app/chat) · [How it works](https://querymind-analytics.vercel.app/how-it-works) · [System design](https://querymind-analytics.vercel.app/system-design)

## Try it

1. Ask **“Which delivery city had the highest order return rate for March 2026?”**
2. Follow up with **“Which product categories contributed the most returned units there?”** The chat carries over the city and date range.
3. Ask **“Show that as a bar chart.”** The chart uses the saved results.

Open **How this was calculated** to see the executed SQL, filters, and source tables. Under **Data**, you can explore the schema, read business definitions, and filter table rows with exact row counts. Use the sidebar to reopen or delete saved chats.

For a live model-generated query, start a new chat and ask **“Using Captured payments, how much did customers pay for whole orders containing Electronics, by delivery city?”**

## How it works

![QueryMind architecture from React chat through the PostgreSQL job queue, SQL validation, and read-only execution](docs/architecture.png)

- **React and TypeScript** show query progress as it happens through Server-Sent Events (SSE).
- **FastAPI** saves each turn to a PostgreSQL queue. A worker runs the turn and saves progress so chat can pick up after a reconnect.
- **Groq** uses the database schema and relevant business definitions to propose SQL or ask for clarification. QueryMind checks the SQL and runs it with read-only PostgreSQL access, a five-second timeout, and a 100-row result limit.

The live frontend runs on **Vercel**, the API on **Render**, and PostgreSQL on **Neon**.

## How results are checked

The evaluation suite compares returned rows with independently written SQL across two versions of the dataset.

| Suite | Exact query results | Correct clarification decisions |
| --- | ---: | ---: |
| Original held-out suite | 86/108 | 12/12 |
| Fresh reliability suite | 14/16 | 4/4 |

The [benchmark report](backend/evaluation/results/milestone_4.md) includes timing, token usage, and examples where the model returned the wrong result. [GitHub Actions](.github/workflows/ci.yml) runs lint, backend unit tests, and the frontend build without calling Groq.

## Run locally

You’ll need PostgreSQL, Python 3.12 with `uv`, Node.js 22, and a Groq API key for live model requests.

<details>
<summary>Set up a local database and start the app</summary>

From the repository root, create a database using the 24-order fixture. Run this as a PostgreSQL user that can create databases and roles.

```sh
createdb querymind_fixture
psql -X -d querymind_fixture -v ON_ERROR_STOP=1 --single-transaction \
  -f backend/db/migrations/001_marketplace.sql \
  -f backend/db/seeds/001_demo_marketplace.sql \
  -f backend/db/migrations/002_query_reader.sql \
  -f backend/db/migrations/003_chat.sql \
  -f backend/db/migrations/005_business_definitions.sql \
  -f backend/db/migrations/006_sessions.sql \
  -f backend/db/migrations/007_delete_chats.sql
```

Set local passwords for `querymind_reader` and `querymind_chat` with `\password` in psql. Add these settings to `backend/.env` and replace the placeholders. URL-encode special characters in passwords.

```dotenv
GROQ_API_KEY=your_groq_key
QUERYMIND_DATABASE_URL=postgresql://querymind_reader:password@127.0.0.1:5432/querymind_fixture
QUERYMIND_CHAT_DATABASE_URL=postgresql://querymind_chat:password@127.0.0.1:5432/querymind_fixture
```

Start the backend and frontend in separate terminals from the repository root.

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

Open [localhost:5173/chat](http://localhost:5173/chat) and try the Electronics payments question. To edit business definitions locally, set a private `QUERYMIND_OWNER_TOKEN` in `backend/.env`, restart the API, and sign in under **Data → Business definitions → Owner access**.

</details>
