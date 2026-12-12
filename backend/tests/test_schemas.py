import json

import pytest
from pydantic import ValidationError

from app.schemas import ReportData
from conftest import REPORT


def parse(**changes):
    return ReportData.model_validate_json(json.dumps({**REPORT, **changes}))


def test_parses_a_complete_answer():
    assert parse().model_dump() == REPORT


@pytest.mark.parametrize("changes", [
    {"extra": 1},
    {"company_name": ""},
    {"metrics": [{**REPORT["metrics"][0], "value": "lots"}]},
    {"metrics": [{**REPORT["metrics"][0], "value": float("nan")}]},
    {"risks": [{**REPORT["risks"][0], "severity": "extreme"}]},
    {"cashflow_items": [{**REPORT["cashflow_items"][0], "direction": "sideways"}]},
])
def test_rejects_answers_outside_the_schema(changes):
    with pytest.raises(ValidationError):
        parse(**changes)


def test_long_text_is_cut_to_the_column_size():
    assert len(parse(company_name="x" * 500).company_name) == 200


@pytest.mark.parametrize("blank", ["", "  "])
def test_a_blank_ticker_means_no_ticker(blank):
    # Models sometimes answer "" instead of null for a company that isn't listed.
    assert parse(ticker=blank).ticker is None
