"""The public CSV for Power BI: demo rows only."""
import csv
import io

from sqlalchemy import text

from app import db

_QUERY = text(
    f"SELECT * FROM {db.VIEW} WHERE is_demo = 1 ORDER BY company_name, fiscal_period, metric_id"
)


def _safe(value):
    """Stop spreadsheets running a text cell as a formula. Numbers are left alone."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def metrics_csv() -> str:
    with db.session() as s:
        result = s.execute(_QUERY)
        columns = [name for name in result.keys() if name != "is_demo"]
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(columns)
        for row in result.mappings():
            writer.writerow([_safe(row[name]) for name in columns])
    return buffer.getvalue()
