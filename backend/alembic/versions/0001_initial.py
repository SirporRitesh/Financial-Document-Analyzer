"""initial tables, indexes and analytics view"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Plain SQL that SQLite, MySQL and TiDB all read the same way.
VIEW_SQL = """
CREATE VIEW v_financial_analytics_summary AS
SELECT r.id AS report_id, r.company_name, r.ticker, r.fiscal_period,
       m.id AS metric_id, m.name AS metric_name, m.category AS metric_category,
       m.value, m.unit, m.yoy_change_pct, m.source_page, r.source_url, r.is_demo
FROM reports r
JOIN financial_metrics m ON m.report_id = r.id
"""


def _id():
    return sa.Column("id", sa.Integer, primary_key=True)


def _report_id():
    return sa.Column(
        "report_id", sa.Integer, sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )


def _str(name, length, nullable=False):
    return sa.Column(name, sa.String(length), nullable=nullable)


def upgrade() -> None:
    op.create_table(
        "reports",
        _id(),
        _str("demo_key", 100, True),
        _str("owner_hash", 64, True),
        sa.Column("is_demo", sa.Boolean, nullable=False),
        _str("company_name", 200),
        _str("ticker", 50, True),
        _str("fiscal_period", 50),
        sa.Column("executive_summary", sa.Text, nullable=False),
        _str("source_url", 500, True),
        _str("model", 100, True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("demo_key"),
    )
    op.create_index("ix_reports_owner_hash", "reports", ["owner_hash"])
    op.create_index("ix_reports_company_period", "reports", ["company_name", "fiscal_period"])

    op.create_table(
        "financial_metrics",
        _id(),
        _report_id(),
        _str("fiscal_period", 50),
        _str("name", 200),
        _str("category", 100),
        sa.Column("value", sa.Double, nullable=False),
        _str("unit", 50),
        sa.Column("yoy_change_pct", sa.Double),
        sa.Column("source_page", sa.Integer),
    )
    op.create_index("ix_financial_metrics_report_id", "financial_metrics", ["report_id"])
    op.create_index(
        "ix_metrics_category_period", "financial_metrics", ["category", "fiscal_period"]
    )

    op.create_table(
        "risk_assessments",
        _id(),
        _report_id(),
        _str("fiscal_period", 50),
        _str("category", 100),
        _str("severity", 10),
        sa.Column("summary", sa.Text, nullable=False),
    )
    op.create_index("ix_risk_assessments_report_id", "risk_assessments", ["report_id"])
    op.create_index("ix_risks_category_period", "risk_assessments", ["category", "fiscal_period"])

    op.create_table(
        "cashflow_items",
        _id(),
        _report_id(),
        _str("label", 200),
        sa.Column("amount", sa.Double, nullable=False),
        _str("direction", 10),
    )
    op.create_index("ix_cashflow_items_report_id", "cashflow_items", ["report_id"])

    op.create_table(
        "analysis_usage",
        _id(),
        sa.Column("day", sa.Date, nullable=False),
        _str("visitor_hash", 64),
        _str("ip_hash", 64),
    )
    op.create_index("ix_analysis_usage_day", "analysis_usage", ["day"])

    op.execute(VIEW_SQL)


def downgrade() -> None:
    op.execute("DROP VIEW v_financial_analytics_summary")
    for table in ("analysis_usage", "cashflow_items", "risk_assessments",
                  "financial_metrics", "reports"):
        op.drop_table(table)
