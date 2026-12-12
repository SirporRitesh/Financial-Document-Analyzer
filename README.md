# Financial Document Analyzer

A FastAPI service that sends a company financial report (PDF) to Google Gemini and returns a
plain-text analysis.

**Current state:** API only. Structured metrics, a database, a web interface and a Power BI
dashboard are planned and not built yet.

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

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Health check |
| POST | `/analyze` | Multipart form: `file` (PDF), optional `query` (up to 2000 characters) |

Uploads must be readable, unencrypted PDFs of at most 10 MB and 100 pages. The application does
not store them or write their contents or names to its logs.

**Privacy:** the document is sent to Google. On Gemini's free tier, Google may use it to improve
its products, so do not upload personal or confidential files.

## Test

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

Tests use a fake Gemini client and need no API key.
