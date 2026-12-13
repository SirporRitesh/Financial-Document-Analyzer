import json

import httpx2
import pytest

from app import gemini
from conftest import REPORT, make_pdf, upload


def keys_in(node):
    if isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from keys_in(value)
    elif isinstance(node, list):
        for value in node:
            yield from keys_in(value)


def test_real_sdk_request_keeps_the_key_in_a_header_and_sends_the_schema(client, monkeypatch):
    sent = []

    def fake_send(request):
        sent.append(request)
        part = {"text": json.dumps(REPORT)}
        body = {"candidates": [{"content": {"role": "model", "parts": [part]}}]}
        return httpx2.Response(200, json=body, request=request)

    real_send = httpx2.Client.send
    monkeypatch.setenv("GEMINI_API_KEY", "header-only-key")
    monkeypatch.setattr(
        httpx2.Client, "send",
        lambda self, request, **kw: fake_send(request)
        if request.url.host.endswith("googleapis.com") else real_send(self, request, **kw),
    )

    response = upload(client, make_pdf())

    assert response.status_code == 201
    [request] = sent
    assert request.headers["x-goog-api-key"] == "header-only-key"
    assert "header-only-key" not in str(request.url)
    assert "authorization" not in request.headers  # an API key is never sent as a bearer token
    assert request.url.path.endswith("/models/gemini-3.5-flash-lite:generateContent")
    config = json.loads(request.content)["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert set(config["responseSchema"]["properties"]) == set(REPORT)
    used = set(keys_in(config["responseSchema"]))
    assert not used & {"additionalProperties", "additional_properties", "default", "$ref", "$defs"}


def fake_api(monkeypatch, *statuses):
    """Answers the real SDK's requests with these statuses in turn; returns the models asked."""
    asked = []
    remaining = list(statuses)
    real_send = httpx2.Client.send

    def send(self, request, **kw):
        if not request.url.host.endswith("googleapis.com"):
            return real_send(self, request, **kw)
        asked.append(request.url.path.rsplit("/", 1)[1].split(":")[0])
        status = remaining.pop(0)
        if status == 200:
            part = {"text": json.dumps(REPORT)}
            body = {"candidates": [{"content": {"role": "model", "parts": [part]}}]}
        else:
            reason = {503: "UNAVAILABLE", 500: "INTERNAL"}[status]
            body = {"error": {"code": status, "status": reason, "message": "no"}}
        return httpx2.Response(status, json=body, request=request)

    monkeypatch.setenv("GEMINI_API_KEY", "header-only-key")
    monkeypatch.setattr(gemini, "RETRY_DELAY_SECONDS", 0)
    monkeypatch.setattr(httpx2.Client, "send", send)
    return asked


@pytest.mark.parametrize(
    ("statuses", "models"),
    [
        ((503, 200), ["gemini-3.5-flash-lite"] * 2),
        ((503, 503, 200), ["gemini-3.5-flash-lite"] * 2 + ["gemini-3.6-flash"]),
    ],
)
def test_503_is_retried_then_falls_back(client, monkeypatch, statuses, models):
    asked = fake_api(monkeypatch, *statuses)

    response = upload(client, make_pdf())

    assert response.status_code == 201
    assert asked == models
    assert response.json()["model"] == models[-1]  # the model that actually answered


def test_other_server_errors_are_not_retried(client, monkeypatch):
    asked = fake_api(monkeypatch, 500)

    assert upload(client, make_pdf()).status_code == 502
    assert asked == ["gemini-3.5-flash-lite"]


def test_fallback_model_as_primary_is_only_retried_once(client, monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.6-flash")
    asked = fake_api(monkeypatch, 503, 503)

    assert upload(client, make_pdf()).status_code == 503
    assert asked == ["gemini-3.6-flash"] * 2
