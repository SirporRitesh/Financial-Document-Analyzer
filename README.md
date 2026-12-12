# Financial Document Analyzer

A web app and FastAPI service that sends a company financial report (PDF) to Google Gemini, gets back
structured data (metrics, risks, cash flow items), stores it in a database and serves it over
a small API, with a CSV export for Power BI.

**Current state:** runs locally. Deployment is planned and not done yet.

## Run it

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

Open http://127.0.0.1:5173. `npm run build` writes static files to `frontend/dist/`; FastAPI does
not serve them yet.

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

**What is stored:** the data extracted from a PDF, a hash of the visitor token, and for rate
limiting a hash of the IP address. The PDF itself and its filename are not kept, and neither
contents nor names are logged. There is no delete endpoint yet.

**Privacy:** the document is sent to Google. On Gemini's free tier, Google may use it to improve
its products, so do not upload personal or confidential files.

## Database

SQLite by default (`fintrack.db`). For MySQL 8 or TiDB Cloud set `DATABASE_URL` and, for TLS,
`DB_SSL=true` (see [.env.example](.env.example)). The server applies Alembic migrations and adds
the demo reports when it starts; `python -m app.seed` in `backend/` does the same by hand.

`v_financial_analytics_summary` is a SQL view with one row per metric, which the CSV export reads.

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

Tests use a fake Gemini client and need no API key. CI runs them on SQLite and MySQL 8.

Frontend tests, from `frontend/`: `npm test` (Vitest) and `npx playwright test` (browser test
against the real API with a fake Gemini client; run `npx playwright install chromium` once).
