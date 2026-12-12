import logging

from conftest import make_pdf, upload

SECRETS = ["SECRET-KEY-123", "SECRET-FILENAME", "SECRET-QUERY", "SECRET-CONTENT", "SECRET-ERROR"]


def test_logs_never_contain_keys_names_queries_contents_or_errors(
    client, fake_gemini, monkeypatch, caplog
):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("GEMINI_API_KEY", "SECRET-KEY-123")
    name = "SECRET-FILENAME.pdf"

    upload(client, make_pdf(), name=name, query="SECRET-QUERY")
    upload(client, b"%PDF-SECRET-CONTENT", name=name)
    upload(client, b"SECRET-CONTENT", name=name)
    fake_gemini.text = '{"company_name": "SECRET-CONTENT"}'
    upload(client, make_pdf(), name=name)
    fake_gemini.error = RuntimeError("SECRET-ERROR https://example.test?key=SECRET-KEY-123")
    upload(client, make_pdf(), name=name)

    assert "analysis failed" in caplog.text
    for secret in SECRETS:
        assert secret not in caplog.text


def test_database_failures_do_not_reach_the_logs_or_the_client(client, monkeypatch, caplog):
    from app import main

    def explode(*args, **kwargs):
        raise RuntimeError("SECRET-ERROR mysql+pymysql://user:SECRET-KEY-123@host/db")

    monkeypatch.setattr(main.db, "session", explode)

    response = client.get("/api/reports")

    assert response.status_code == 500
    assert response.json() == {"detail": "Something went wrong."}
    assert "SECRET" not in caplog.text


def test_http_client_loggers_do_not_report_requests(caplog):
    caplog.set_level(logging.DEBUG)
    for name in ("httpx", "httpx2", "httpcore", "httpcore2", "google_genai"):
        assert logging.getLogger(name).getEffectiveLevel() >= logging.WARNING, name
