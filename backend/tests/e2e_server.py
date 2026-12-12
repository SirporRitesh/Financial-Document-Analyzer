"""The real API on a throwaway, seeded database with a fake Gemini. For Playwright only.

It reads no .env file and cannot reach Google: the Gemini client is replaced.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

directory = tempfile.mkdtemp(prefix="fda-e2e-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(directory, 'e2e.db').as_posix()}"
os.environ["GEMINI_API_KEY"] = "e2e-fake-key"

import uvicorn  # noqa: E402

from app import gemini  # noqa: E402
from app.main import app  # noqa: E402

REPORT = {
    "company_name": "Uploaded Example Inc.",
    "ticker": None,
    "fiscal_period": "FY2025",
    "executive_summary": "A report returned by the fake model.",
    "metrics": [
        {"name": "Revenue", "category": "income_statement", "value": 500.0,
         "unit": "USD millions", "yoy_change_pct": 25.0, "source_page": 1},
    ],
    "risks": [{"category": "market", "severity": "medium", "summary": "A sample risk."}],
    "cashflow_items": [],
}


class FakeClient:
    def __enter__(self):
        self.models = self
        return self

    def __exit__(self, *exc):
        return False

    def generate_content(self, **_):
        return type("Response", (), {"text": json.dumps(REPORT)})()


gemini.create_client = lambda api_key: FakeClient()
uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("E2E_API_PORT") or 8765))
