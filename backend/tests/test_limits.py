import app.main
from conftest import make_pdf, new_client, upload


def test_each_visitor_has_a_daily_allowance(client, fake_gemini, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_VISITOR", "2")

    codes = [upload(client, make_pdf()).status_code for _ in range(3)]

    assert codes == [201, 201, 429]
    assert len(fake_gemini.calls) == 2


def test_dropping_the_token_does_not_reset_the_allowance(fake_gemini, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_VISITOR", "1")

    assert upload(new_client(), make_pdf()).status_code == 201
    assert upload(new_client(), make_pdf()).status_code == 429


def test_behind_a_proxy_the_address_comes_from_the_configured_header(fake_gemini, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_VISITOR", "1")
    monkeypatch.setenv("CLIENT_IP_HEADER", "CF-Connecting-IP")

    def from_address(ip):
        return upload(new_client(), make_pdf(), headers={"CF-Connecting-IP": ip}).status_code

    assert [from_address("192.0.2.1"), from_address("192.0.2.1")] == [201, 429]
    assert from_address("192.0.2.2") == 201


def test_address_headers_are_ignored_unless_configured(fake_gemini, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_VISITOR", "1")

    def from_address(ip):
        return upload(new_client(), make_pdf(), headers={"CF-Connecting-IP": ip}).status_code

    assert [from_address("192.0.2.1"), from_address("192.0.2.2")] == [201, 429]


def test_there_is_a_daily_cap_across_all_visitors(client, fake_gemini, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_DAILY_TOTAL", "1")

    assert upload(client, make_pdf()).status_code == 201
    response = upload(new_client(), make_pdf())

    assert response.status_code == 429
    assert response.json() == {"detail": "The daily analysis limit has been reached."}


def test_rejected_files_do_not_use_up_the_allowance(client, fake_gemini, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_VISITOR", "1")

    upload(client, b"not a pdf")

    assert upload(client, make_pdf()).status_code == 201


def test_declared_oversized_body_is_refused(client, fake_gemini, monkeypatch):
    monkeypatch.setattr(app.main, "MAX_BODY_SIZE", 100)

    response = upload(client, make_pdf())

    assert response.status_code == 413
    assert response.json() == {"detail": "Request body too large."}
    assert fake_gemini.calls == []


def test_oversized_body_without_a_length_is_cut_off(client, fake_gemini, monkeypatch):
    monkeypatch.setattr(app.main, "MAX_BODY_SIZE", 100)
    head = (b'--b\r\nContent-Disposition: form-data; name="file"; filename="a.pdf"\r\n'
            b"Content-Type: application/pdf\r\n\r\n")

    response = client.post(
        "/api/analyze",
        content=iter([head, b"%PDF-" + b"x" * 500, b"\r\n--b--\r\n"]),
        headers={"content-type": "multipart/form-data; boundary=b"},
    )

    assert response.status_code == 413
    assert fake_gemini.calls == []
