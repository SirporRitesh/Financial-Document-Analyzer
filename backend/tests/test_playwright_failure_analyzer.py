"""The CI script that classifies Playwright failures, with a fake Gemini client."""
import json
import os
import subprocess
import sys
from pathlib import Path

import httpx2
import pytest
from google.genai import errors

from app import gemini

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "analyze_playwright_failures.py"
sys.path.insert(0, str(SCRIPT.parent))
import analyze_playwright_failures as analyzer  # noqa: E402

CATEGORIES = ["application_bug", "test_bug", "environment_issue", "flaky_test"]


@pytest.fixture(autouse=True)
def no_ci_side_effects(monkeypatch):
    # CI's own pytest job sets this; a test must not write into the real summary.
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(gemini, "RETRY_DELAY_SECONDS", 0)


def result(status, retry=0, message=None):
    errors_ = [{"message": message}] if message else []
    return {"status": status, "retry": retry, "errors": errors_}


def spec(title, line, status, *results):
    return {
        "title": title, "file": "smoke.spec.ts", "line": line,
        "tests": [{"projectName": "chromium", "status": status, "results": list(results)}],
    }


def report(*specs, run_errors=()):
    """The shape of Playwright's JSON reporter: a file suite holding describe suites."""
    suite = {"title": "smoke.spec.ts", "specs": [], "suites": [
        {"title": "uploads", "specs": list(specs)},
    ]}
    return {"suites": [suite] if specs else [], "errors": [{"message": m} for m in run_errors]}


FAILED = spec(
    "rejects a bad file", 59, "unexpected",
    result("failed", 0, "\x1b[31mError:\x1b[39m expected 400"),
    result("timedOut", 1, "Test timeout of 30000ms exceeded."),
)
PASSED = spec("downloads the CSV", 45, "expected", result("passed"))


def write(tmp_path, data):
    path = tmp_path / "results.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def answer(fake, *categories):
    fake.text = json.dumps({"failures": [
        {"id": number, "category": category, "root_cause": f"cause {number}",
         "suggested_fix": f"fix {number}", "confidence": 0.8}
        for number, category in enumerate(categories, start=1)
    ]})


def test_parsing_keeps_only_failures_with_location_errors_and_retries():
    [failure] = analyzer.parse_report(report(PASSED, FAILED))

    assert failure.title == "uploads › rejects a bad file [chromium]"
    assert (failure.file, failure.line, failure.retries) == ("smoke.spec.ts", 59, 1)
    assert "Error: expected 400" in failure.error  # terminal colours removed
    assert "Test timeout of 30000ms exceeded." in failure.error


def test_a_test_that_passed_on_retry_is_still_reported():
    flaky = spec("loads", 3, "flaky", result("failed", 0, "boom"), result("passed", 1))

    [failure] = analyzer.parse_report(report(flaky))

    assert (failure.status, failure.retries) == ("flaky", 1)


def test_errors_outside_any_test_count_as_a_failure():
    [failure] = analyzer.parse_report(report(run_errors=["webServer did not start"]))

    assert failure.title == "Playwright run error"
    assert failure.error == "webServer did not start"


@pytest.mark.parametrize("category", CATEGORIES)
def test_each_category_reaches_the_summary(category, tmp_path, fake_gemini, capsys):
    answer(fake_gemini, category)

    assert analyzer.main([write(tmp_path, report(FAILED))]) == 0

    out = capsys.readouterr().out
    for expected in (category, "cause 1", "fix 1", "80%", "smoke.spec.ts:59", "Retries: 1"):
        assert expected in out
    [call] = fake_gemini.calls
    assert call["model"] == "gemini-3.5-flash-lite"
    assert call["config"].response_schema is analyzer.Triage
    assert "expected 400" in call["contents"]


def test_an_unknown_category_is_not_accepted(tmp_path, fake_gemini, capsys):
    answer(fake_gemini, "cosmic_rays")

    assert analyzer.main([write(tmp_path, report(FAILED))]) == 1

    out = capsys.readouterr().out
    assert "cosmic_rays" not in out
    assert "not classified" in out


def test_a_clean_run_calls_nothing(tmp_path, fake_gemini, capsys):
    assert analyzer.main([write(tmp_path, report(PASSED))]) == 0

    assert "No failed or flaky tests" in capsys.readouterr().out
    assert fake_gemini.calls == []


def test_overload_is_retried_then_falls_back(tmp_path, fake_gemini, capsys):
    answer(fake_gemini, "environment_issue")
    good = fake_gemini.generate_content
    body = {"error": {"code": 503, "status": "UNAVAILABLE", "message": "busy"}}

    def busy_twice(**kwargs):
        response = good(**kwargs)
        if len(fake_gemini.calls) < 3:
            raise errors.ServerError(503, body)
        return response

    fake_gemini.generate_content = busy_twice

    assert analyzer.main([write(tmp_path, report(FAILED))]) == 0

    assert [c["model"] for c in fake_gemini.calls] == [
        "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.6-flash"
    ]
    assert "gemini-3.6-flash" in capsys.readouterr().out


def test_a_gemini_failure_still_lists_the_tests(tmp_path, fake_gemini, capsys):
    fake_gemini.error = RuntimeError("secret-detail")

    assert analyzer.main([write(tmp_path, report(FAILED))]) == 1

    captured = capsys.readouterr()
    assert "rejects a bad file" in captured.out and "not classified" in captured.out
    assert "RuntimeError" in captured.err
    assert "secret-detail" not in captured.out + captured.err


def test_the_key_is_never_sent_as_text_or_printed(tmp_path, fake_gemini, capsys):
    answer(fake_gemini, "test_bug")
    leaky = spec("leaks", 1, "unexpected", result("failed", 0, "header was test-key"))

    analyzer.main([write(tmp_path, report(leaky))])

    assert "test-key" not in fake_gemini.calls[0]["contents"]
    assert "test-key" not in capsys.readouterr().out


def test_the_summary_is_appended_for_github_actions(tmp_path, fake_gemini, monkeypatch):
    summary = tmp_path / "summary.md"
    summary.write_text("earlier step\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    answer(fake_gemini, "application_bug")

    analyzer.main([write(tmp_path, report(FAILED))])

    text = summary.read_text(encoding="utf-8")
    assert text.startswith("earlier step\n")
    assert "application_bug" in text


def run_cli(path):
    return subprocess.run(
        [sys.executable, str(SCRIPT), path], capture_output=True, encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},  # a Windows console
    )


def test_cli_clean_run(tmp_path):
    done = run_cli(write(tmp_path, report(PASSED)))

    assert done.returncode == 0, done.stderr
    assert "No failed or flaky tests" in done.stdout


def test_cli_without_a_key_lists_failures_unclassified(tmp_path):
    done = run_cli(write(tmp_path, report(FAILED)))

    assert done.returncode == 1
    assert "uploads › rejects a bad file" in done.stdout
    assert "GEMINI_API_KEY is not set" in done.stderr


def test_cli_missing_report(tmp_path):
    done = run_cli(str(tmp_path / "nothing.json"))

    assert done.returncode == 1
    assert "could not read" in done.stderr


def test_the_real_sdk_accepts_the_schema(tmp_path, monkeypatch, capsys):
    """The fake above skips the SDK, which has to turn Triage into a Gemini schema."""
    sent = []
    text = json.dumps({"failures": [
        {"id": 1, "category": "test_bug", "root_cause": "r", "suggested_fix": "f",
         "confidence": 1}
    ]})

    def send(self, request, **kw):
        sent.append(json.loads(request.content))
        body = {"candidates": [{"content": {"role": "model", "parts": [{"text": text}]}}]}
        return httpx2.Response(200, json=body, request=request)

    monkeypatch.setenv("GEMINI_API_KEY", "header-only-key")
    monkeypatch.setattr(httpx2.Client, "send", send)

    assert analyzer.main([write(tmp_path, report(FAILED))]) == 0

    schema = sent[0]["generationConfig"]["responseSchema"]
    verdict = schema["properties"]["failures"]["items"]["properties"]
    assert verdict["category"]["enum"] == CATEGORIES
