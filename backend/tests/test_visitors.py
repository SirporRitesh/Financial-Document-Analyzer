from app import seed
from conftest import make_pdf, new_client, upload

HEADER = "X-Visitor-Token"


def ids(client, **kw):
    return {r["id"] for r in client.get("/api/reports", **kw).json()["items"]}


def test_a_new_visitor_gets_a_token_as_header_and_cookie(client, fake_gemini):
    response = upload(client, make_pdf())

    token = response.headers[HEADER]
    assert len(token) >= 32
    assert response.cookies["visitor_token"] == token
    assert "HttpOnly" in response.headers["set-cookie"]


def test_uploads_are_private_and_demo_reports_are_public(client, fake_gemini):
    seed.seed()
    demo = ids(client)
    mine = upload(client, make_pdf()).json()["id"]
    stranger = new_client()

    assert ids(client) == demo | {mine}
    assert ids(stranger) == demo
    assert stranger.get(f"/api/reports/{mine}").status_code == 404
    assert stranger.get(f"/api/reports/{next(iter(demo))}").status_code == 200


def test_the_token_header_works_without_cookies(client, fake_gemini):
    response = upload(client, make_pdf())
    token, mine = response.headers[HEADER], response.json()["id"]

    assert new_client().get(f"/api/reports/{mine}", headers={HEADER: token}).status_code == 200
    assert new_client().get(f"/api/reports/{mine}", headers={HEADER: "x" * 43}).status_code == 404


def test_guessable_tokens_are_replaced(client, fake_gemini):
    response = upload(client, make_pdf(), headers={HEADER: "abc"})

    assert response.headers[HEADER] != "abc"


def test_unknown_report_is_not_found(client):
    assert client.get("/api/reports/999999").json() == {"detail": "Report not found."}


def test_the_list_carries_headline_figures_and_risk_counts(client, fake_gemini):
    upload(client, make_pdf())

    [item] = client.get("/api/reports").json()["items"]

    assert item["headline"] == {
        "name": "Revenue", "value": 1200.5, "unit": "USD millions", "yoy_change_pct": 8.2
    }
    assert item["risk_counts"] == {"high": 1, "medium": 0, "low": 0}
