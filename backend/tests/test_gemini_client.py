import json

import httpx2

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
    assert request.url.path.endswith("/models/gemini-3.6-flash:generateContent")
    config = json.loads(request.content)["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert set(config["responseSchema"]["properties"]) == set(REPORT)
    used = set(keys_in(config["responseSchema"]))
    assert not used & {"additionalProperties", "additional_properties", "default", "$ref", "$defs"}
