import csv
import io
import json

from app import seed
from conftest import REPORT, make_pdf, upload


def rows(client):
    response = client.get("/api/export/metrics.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "metrics.csv" in response.headers["content-disposition"]
    return list(csv.DictReader(io.StringIO(response.text)))


def test_exports_one_row_per_demo_metric(client):
    seed.seed()

    exported = rows(client)

    assert len(exported) == sum(len(r["metrics"]) for r in seed.load())
    assert {"company_name", "fiscal_period", "metric_name", "value", "unit",
            "yoy_change_pct", "source_page", "source_url"} <= set(exported[0])
    assert all(r["source_url"].startswith("https://www.sec.gov/") for r in exported)


def test_visitor_uploads_are_never_exported(client, fake_gemini):
    fake_gemini.text = json.dumps(REPORT)
    upload(client, make_pdf())

    assert rows(client) == []


def test_formulas_are_neutralised_but_negative_numbers_survive(client, monkeypatch):
    hostile = {**REPORT, "company_name": '=HYPERLINK("x")', "source_url": "https://www.sec.gov/x",
               "demo_key": "hostile"}
    monkeypatch.setattr(seed, "load", lambda: [hostile])
    seed.seed()

    exported = rows(client)

    assert exported[0]["company_name"] == '\'=HYPERLINK("x")'
    assert exported[1]["value"] == "-40.0"
