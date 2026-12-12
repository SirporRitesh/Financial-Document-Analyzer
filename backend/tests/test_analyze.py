import json

import pytest
from google.genai import errors

from app.schemas import ReportData
from conftest import REPORT, make_pdf, upload


def test_stores_and_returns_the_structured_report(client, fake_gemini):
    data = make_pdf()

    response = upload(client, data, query="What was revenue?")

    assert response.status_code == 201
    body = response.json()
    assert {k: body[k] for k in REPORT} == REPORT
    assert (body["model"], body["is_demo"]) == ("gemini-3.6-flash", False)
    assert client.get(f"/api/reports/{body['id']}").json() == body


def test_asks_the_model_for_json_matching_the_schema(client, fake_gemini):
    data = make_pdf()

    upload(client, data, query="What was revenue?")

    [call] = fake_gemini.calls
    part, prompt = call["contents"]
    assert (part.inline_data.data, part.inline_data.mime_type) == (data, "application/pdf")
    assert "What was revenue?" in prompt
    assert call["config"].response_mime_type == "application/json"
    assert call["config"].response_schema is ReportData


def test_model_can_be_chosen_with_an_environment_variable(client, fake_gemini, monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    upload(client, make_pdf())

    assert fake_gemini.calls[0]["model"] == "gemini-3.5-flash-lite"


def test_missing_key_is_a_service_error(client):
    response = upload(client, make_pdf())

    assert response.status_code == 503
    assert response.json() == {"detail": "Analysis is not configured."}


def test_model_failure_does_not_leak_details(client, fake_gemini):
    fake_gemini.error = RuntimeError("boom at C:/internal/path?key=abc")

    response = upload(client, make_pdf())

    assert response.status_code == 502
    assert response.json() == {"detail": "The analysis service failed. Please try again."}


def test_exhausted_model_quota_is_reported_as_unavailable(client, fake_gemini, caplog):
    fake_gemini.error = errors.ClientError(
        429, {"error": {"status": "RESOURCE_EXHAUSTED", "message": "SECRET-DETAIL"}}
    )

    response = upload(client, make_pdf())

    assert response.status_code == 503
    assert response.json() == {"detail": "The analysis service is over quota. Please try again later."}
    assert "status=429 reason=RESOURCE_EXHAUSTED" in caplog.text
    assert "SECRET-DETAIL" not in caplog.text


def test_answers_that_do_not_match_the_schema_are_rejected(client, fake_gemini):
    bad = [None, "plain text", json.dumps({**REPORT, "surprise": 1}),
           json.dumps({k: v for k, v in REPORT.items() if k != "metrics"})]
    for text in bad:
        fake_gemini.text = text
        assert upload(client, make_pdf()).status_code == 502
    assert client.get("/api/reports").json()["items"] == []


@pytest.mark.parametrize(("code", "status"), [
    (401, "UNAUTHENTICATED"), (403, "PERMISSION_DENIED"), (404, "NOT_FOUND"),
])
def test_a_rejected_key_or_model_is_not_blamed_on_the_document(
    client, fake_gemini, caplog, code, status
):
    fake_gemini.error = errors.ClientError(
        code, {"error": {"status": status, "message": "SECRET-DETAIL"}}
    )

    response = upload(client, make_pdf())

    assert response.status_code == 503
    assert response.json() == {"detail": "Analysis is not configured correctly."}
    assert f"status={code} reason={status}" in caplog.text
    assert "SECRET-DETAIL" not in caplog.text
