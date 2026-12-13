"""The built web app and the API served from one origin."""
import importlib.util

import pytest
from fastapi.testclient import TestClient

INDEX = "<!doctype html><title>spa</title>"
BROWSER = {"Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}


def client_for(monkeypatch, dist):
    """A second copy of app.main, wired as it would be with this build directory."""
    monkeypatch.setenv("FRONTEND_DIST", str(dist))
    spec = importlib.util.find_spec("app.main")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return TestClient(module.app)


@pytest.fixture
def web(monkeypatch, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX, encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("outside", encoding="utf-8")
    return client_for(monkeypatch, dist)


def test_the_web_app_is_served_at_the_root(web):
    page = web.get("/", headers=BROWSER)

    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    assert page.text == INDEX
    assert web.get("/assets/app.js").text == "console.log(1)"


def test_api_and_docs_win_over_the_web_app(web):
    assert web.get("/api/health", headers=BROWSER).json() == {"status": "ok"}
    assert "swagger-ui" in web.get("/docs", headers=BROWSER).text
    assert "/api/analyze" in web.get("/openapi.json").json()["paths"]
    assert web.get("/api/analyze").status_code == 405


@pytest.mark.parametrize("path", ["/api/nope", "/nope", "/assets/nope.js", "/..%2fsecret.txt"])
def test_unknown_paths_are_not_found_rather_than_the_web_page(web, path):
    response = web.get(path, headers=BROWSER)

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_without_a_build_the_root_answers_as_the_api(monkeypatch, tmp_path):
    client = client_for(monkeypatch, tmp_path / "missing")

    assert client.get("/").json() == {"message": "Financial Document Analyzer API is running"}
