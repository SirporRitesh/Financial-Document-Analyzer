import io
import socket

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app import gemini
from app.main import app

_real_connect = socket.socket.connect


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    """No real credentials and no network: tests can never reach Gemini."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(name, raising=False)

    def loopback_only(sock, address):
        if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "::1"):
            raise AssertionError("tests must not open network connections")
        return _real_connect(sock, address)

    monkeypatch.setattr(socket.socket, "connect", loopback_only)


class FakeGemini:
    """Stands in for genai.Client at the network boundary."""

    def __init__(self):
        self.text = "mock analysis"
        self.error = None
        self.calls = []
        self.models = self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def generate_content(self, *, model, contents):
        self.calls.append({"model": model, "contents": contents})
        if self.error:
            raise self.error
        return type("Response", (), {"text": self.text})()


@pytest.fixture
def fake_gemini(monkeypatch):
    fake = FakeGemini()
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(gemini, "create_client", lambda api_key: fake)
    return fake


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


def make_pdf(pages=1, password=None):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=72, height=72)
    if password:
        writer.encrypt(password)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def upload(client, data, name="report.pdf", content_type="application/pdf", **form):
    return client.post("/analyze", files={"file": (name, data, content_type)}, data=form)
