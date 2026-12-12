import httpx2

from conftest import make_pdf, upload


def test_real_sdk_sends_the_key_in_a_header_and_never_in_the_url(client, monkeypatch):
    sent = []

    def fake_send(self, request, **kwargs):
        sent.append(request)
        body = {"candidates": [{"content": {"role": "model", "parts": [{"text": "ok"}]}}]}
        return httpx2.Response(200, json=body, request=request)

    real_send = httpx2.Client.send
    monkeypatch.setenv("GEMINI_API_KEY", "header-only-key")
    monkeypatch.setattr(
        httpx2.Client, "send",
        lambda self, request, **kw: fake_send(self, request, **kw)
        if request.url.host.endswith("googleapis.com") else real_send(self, request, **kw),
    )

    response = upload(client, make_pdf())

    assert response.status_code == 200
    assert response.json()["analysis"] == "ok"
    [request] = sent
    assert request.headers["x-goog-api-key"] == "header-only-key"
    assert "header-only-key" not in str(request.url)
    assert request.url.path.endswith("/models/gemini-3.6-flash:generateContent")
