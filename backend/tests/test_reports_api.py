"""What a visitor and the log see when Gemini is overloaded."""
import pytest
from google.genai import errors

from app import gemini
from conftest import make_pdf, upload


@pytest.fixture(autouse=True)
def no_retry_delay(monkeypatch):
    monkeypatch.setattr(gemini, "RETRY_DELAY_SECONDS", 0)


def overloaded():
    body = {"error": {"code": 503, "status": "UNAVAILABLE", "message": "upstream-detail"}}
    return errors.ServerError(503, body)


def test_persistent_503_names_the_overloaded_model_and_does_not_blame_the_pdf(
    client, fake_gemini
):
    fake_gemini.error = overloaded()

    response = upload(client, make_pdf())

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Upstream Gemini API (gemini-3.6-flash) is temporarily unavailable due to high demand "
        "(503). Please retry shortly or browse the pre-seeded reports."
    )


def test_every_failed_attempt_logs_its_model_but_no_key_or_message(client, fake_gemini, caplog):
    fake_gemini.error = overloaded()

    upload(client, make_pdf())

    lines = [r.getMessage() for r in caplog.records if "analysis failed" in r.getMessage()]
    expected = [
        ("gemini-3.5-flash-lite", 1),
        ("gemini-3.5-flash-lite", 2),
        ("gemini-3.6-flash", 3),
    ]
    assert len(lines) == len(expected)
    for line, (model, attempt) in zip(lines, expected):
        assert f"model={model} attempt={attempt} " in line
        assert line.endswith("error=ServerError status=503 reason=UNAVAILABLE")
    assert "test-key" not in caplog.text
    assert "upstream-detail" not in caplog.text
