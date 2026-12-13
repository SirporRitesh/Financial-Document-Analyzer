import io
import json
import os
import socket

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app import db, gemini
from app.main import app

_real_connect = socket.socket.connect
# CI's MySQL job sets this; otherwise each test gets its own SQLite file.
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
_LOCAL = ("127.0.0.1", "::1")

REPORT = {
    "company_name": "Example Corp",
    "ticker": "EXM",
    "fiscal_period": "FY2025",
    "executive_summary": "Revenue grew.",
    "metrics": [
        {"name": "Revenue", "category": "income_statement", "value": 1200.5,
         "unit": "USD millions", "yoy_change_pct": 8.2, "source_page": 3},
        {"name": "Net income", "category": "income_statement", "value": -40.0,
         "unit": "USD millions", "yoy_change_pct": None, "source_page": None},
    ],
    "risks": [{"category": "market", "severity": "high", "summary": "Competition."}],
    "cashflow_items": [{"label": "Capital expenditure", "amount": 90.0, "direction": "outflow"}],
}


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    """No real credentials and no network: tests can never reach Gemini."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_MODEL", "DB_SSL", "DB_SSL_CA",
                 "RATE_LIMIT_PER_VISITOR", "RATE_LIMIT_DAILY_TOTAL",
                 "CLIENT_IP_HEADER", "FRONTEND_DIST"):
        monkeypatch.delenv(name, raising=False)

    def loopback_only(sock, address):
        if isinstance(address, tuple) and address[0] not in _LOCAL:
            raise AssertionError("tests must not open network connections")
        return _real_connect(sock, address)

    monkeypatch.setattr(socket.socket, "connect", loopback_only)


@pytest.fixture(autouse=True)
def database(isolate, monkeypatch, tmp_path_factory):
    """A freshly migrated database for every test."""
    url = TEST_DATABASE_URL
    if not url:
        url = f"sqlite:///{(tmp_path_factory.mktemp('db') / 'test.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    db.reset_engine()
    if TEST_DATABASE_URL:
        db.downgrade()
    db.upgrade()
    yield
    db.reset_engine()


class FakeGemini:
    """Stands in for genai.Client at the network boundary."""

    def __init__(self):
        self.text = json.dumps(REPORT)
        self.error = None
        self.calls = []
        self.models = self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        if self.error:
            raise self.error
        return type("Response", (), {"text": self.text})()


@pytest.fixture
def fake_gemini(monkeypatch):
    fake = FakeGemini()
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(gemini, "create_client", lambda api_key: fake)
    return fake


def new_client():
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def client():
    return new_client()


def make_pdf(pages=1, password=None):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=72, height=72)
    if password:
        writer.encrypt(password)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def upload(client, data, name="report.pdf", content_type="application/pdf", headers=None, **form):
    return client.post(
        "/api/analyze", files={"file": (name, data, content_type)}, data=form, headers=headers
    )
