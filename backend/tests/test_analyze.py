from conftest import make_pdf, upload


def test_returns_the_model_text_for_a_valid_pdf(client, fake_gemini):
    data = make_pdf()

    response = upload(client, data, query="What was revenue?")

    assert response.status_code == 200
    body = response.json()
    assert body["analysis"] == "mock analysis"
    assert body["model"] == "gemini-3.6-flash"
    [call] = fake_gemini.calls
    part, query = call["contents"]
    assert (part.inline_data.data, part.inline_data.mime_type) == (data, "application/pdf")
    assert query == "What was revenue?"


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


def test_empty_model_answer_is_an_error(client, fake_gemini):
    fake_gemini.text = None

    assert upload(client, make_pdf()).status_code == 502
