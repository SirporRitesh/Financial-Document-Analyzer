# Financial Document Analyzer

A web app and FastAPI service that sends a company financial report (PDF) to Google Gemini, gets back
structured data (metrics, risks, cash flow items), stores it in a database and serves it over
a small API, with a CSV export for Power BI.

**Live demo:** https://financial-document-analyzer-y6rf.onrender.com/ (Render's free plan sleeps
when idle, so the first visit after a pause is slow).

![A sample report: headline figures, charts and risks](docs/web-report.png)

## Architecture

```
browser ──> FastAPI (one container) ──> SQLite / MySQL 8 / TiDB Cloud
              /         React app          │
              /api/*    JSON and CSV       └─> CSV export ──> Power BI Desktop
              /docs     API reference
                 └──> Google Gemini (uploads only)
```

## Run it with Docker

```bash
docker build -t financial-analyzer .
docker run --rm -p 8000:8000 financial-analyzer
```

Open http://127.0.0.1:8000. The four sample reports are there without any configuration; to upload
your own, add `-e GEMINI_API_KEY` with the key exported in your shell. Data is in SQLite inside
the container and is lost when it is removed.

## Run it from source

Needs Python 3.11 and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example ../.env       # then add your key
uvicorn app.main:app --env-file ../.env
```

Interactive API docs: http://127.0.0.1:8000/docs

## Web interface

React, TypeScript, Vite and Recharts: a report library, a report page with charts and risks, PDF
upload and CSV download. Needs Node 22. With the API running:

```bash
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173. After `npm run build`, restart the API and it serves the built app
itself at http://127.0.0.1:8000. Pages use hash URLs (`/#/reports/1`), so no rewrite rules are
needed.

## Power BI dashboard

A one-page Power BI Desktop report built on the sample data: company and metric filters, value by
company, year-on-year change and a detail table. See [powerbi/](powerbi/README.md).

![Power BI dashboard showing revenue for the four sample companies](docs/powerbi-dashboard.png)

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Health check |
| GET | `/api/reports` | Demo reports plus your own (`limit` up to 100, `offset`) |
| GET | `/api/reports/{id}` | One report with metrics, risks and cash flow items |
| POST | `/api/analyze` | Multipart form: `file` (PDF), optional `query` (up to 2000 characters) |
| GET | `/api/export/metrics.csv` | One row per metric, demo reports only |

A [Postman collection](docs/postman_collection.json) covers each endpoint and the error cases.

**Visitors:** there are no accounts. The first upload returns a random token in the
`X-Visitor-Token` header and a `visitor_token` cookie. Only requests carrying it can see that
upload. Demo reports are public.

**Limits:** 5 analyses per visitor (also counted per IP address) and 50 in total per UTC day,
both configurable in `.env`. Uploads must be readable, unencrypted PDFs of at most 10 MB and
100 pages.

**Model:** `gemini-3.5-flash-lite` by default (`GEMINI_MODEL`). If Gemini answers 503
(overloaded), the request is retried once and then sent to `gemini-3.6-flash`. If that fails too,
the error says the model is overloaded. Each failed attempt is logged with its model name.

**What is stored:** the data extracted from a PDF, a hash of the visitor token, and for rate
limiting a hash of the IP address. The PDF itself and its filename are not kept, and neither
contents nor names are logged. There is no delete endpoint yet.

**Privacy:** the document is sent to Google. On Gemini's free tier, Google may use it to improve
its products, so do not upload personal or confidential files.

## Database

SQLite by default (`fintrack.db`). For MySQL 8 or TiDB Cloud set `DATABASE_URL` and, for TLS,
`DB_SSL=true` (see [.env.example](.env.example)). The server applies Alembic migrations and adds
the demo reports when it starts; `python -m app.seed` in `backend/` does the same by hand.

| Table | Holds |
|---|---|
| `reports` | Company, period, summary, source link, and the owner's token hash |
| `financial_metrics` | Many per report: name, category, value, unit, year-on-year change, page |
| `risk_assessments` | Many per report: category, severity, summary |
| `cashflow_items` | Many per report: label, amount, direction |
| `analysis_usage` | Hashes for the daily limits |

`v_financial_analytics_summary` is a SQL view with one row per metric, which the CSV export reads.

## Deploy (Render and TiDB Cloud Starter)

1. In TiDB Cloud, create a Starter cluster and a database in it (`CREATE DATABASE fintrack;`).
2. In Render, create a Blueprint from this repository; it reads [render.yaml](render.yaml).
3. Enter the two secrets Render asks for: `GEMINI_API_KEY`, and `DATABASE_URL` as
   `mysql+pymysql://USER:PASSWORD@HOST:4000/fintrack` (percent-encode special characters in the
   password). TLS with certificate and hostname checks is already on (`DB_SSL=true`).

The container applies migrations and adds the sample reports at startup. Set both secrets:
without `DATABASE_URL` it falls back to SQLite, which Render discards on every restart. Render's
free plan sleeps when idle, so the first request after a pause is slow.

## Demo data

Four annual reports (Apple, Microsoft, NVIDIA, Alphabet). Figures were taken by script from the
SEC's XBRL data for each 10-K, and every report links to its filing. Executive summaries and risk
summaries are short paraphrases; the low/medium/high severity ratings are editorial judgments,
not from the filings. No PDFs are included.

## Test

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

Tests use a fake Gemini client and need no API key. CI runs them on SQLite and MySQL 8, and
builds the Docker image and smoke-tests the running container.

Frontend tests, from `frontend/`: `npm test` (Vitest) and `npx playwright test` (browser test
of the built app served by FastAPI, with a fake Gemini client; run
`npx playwright install chromium` once).

### CI failure triage

When the Playwright tests fail in CI,
[scripts/analyze_playwright_failures.py](scripts/analyze_playwright_failures.py) reads their JSON
report and asks Gemini to label each failed test `application_bug`, `test_bug`,
`environment_issue` or `flaky_test`, with a root cause, a suggested fix and a confidence score.
The result appears in the GitHub Actions job summary. The labels are suggestions whose accuracy
has not been measured; they change no code and do not affect whether CI passes.

It runs only if the repository has a `GEMINI_API_KEY` Actions secret, and sends Google the test
names and error messages, which come from sample data. To run it locally after a failed run, with
the key exported in your shell: `python scripts/analyze_playwright_failures.py` (using the
backend's Python environment).
