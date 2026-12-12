"""What the model must return. Also the shape of the demo seed data.

Fields have no defaults (optional ones are "required but nullable") and no length
keywords: Gemini rejects or mishandles some JSON Schema features. Limits are
applied after parsing, to fit the database columns.
"""
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict


def _text(limit: int):
    def check(value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value[:limit]

    return Annotated[str, AfterValidator(check)]


Name = _text(200)
Category = _text(100)
Short = _text(50)
Long = _text(5000)
# A model may answer "" where it means null.
BlankAsNone = BeforeValidator(lambda v: None if isinstance(v, str) and not v.strip() else v)


class Strict(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        allow_inf_nan=False,
        # The Gemini API does not accept this keyword; extra="forbid" still applies here.
        json_schema_extra=lambda schema: schema.pop("additionalProperties", None),
    )


class Metric(Strict):
    name: Name
    category: Category
    value: float
    unit: Short
    yoy_change_pct: float | None
    source_page: int | None


class Risk(Strict):
    category: Category
    severity: Literal["low", "medium", "high"]
    summary: Long


class CashflowItem(Strict):
    label: Name
    amount: float
    direction: Literal["inflow", "outflow"]


class ReportData(Strict):
    company_name: Name
    ticker: Annotated[Short | None, BlankAsNone]
    fiscal_period: Short
    executive_summary: Long
    metrics: list[Metric]
    risks: list[Risk]
    cashflow_items: list[CashflowItem]
