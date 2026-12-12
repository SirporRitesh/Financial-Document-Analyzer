"""Tables, connections and migrations. SQLite by default, MySQL 8 / TiDB by URL."""
import os
import ssl
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Double, ForeignKey, Index, String, Text, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

from app.schemas import ReportData

BACKEND = Path(__file__).resolve().parents[1]
DEFAULT_URL = "sqlite:///./fintrack.db"
VIEW = "v_financial_analytics_summary"


class Base(DeclarativeBase):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (Index("ix_reports_company_period", "company_name", "fiscal_period"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    demo_key: Mapped[str | None] = mapped_column(String(100), unique=True)
    # SHA-256 of the uploader's token. NULL for demo reports.
    owner_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    is_demo: Mapped[bool] = mapped_column(default=False)
    company_name: Mapped[str] = mapped_column(String(200))
    ticker: Mapped[str | None] = mapped_column(String(50))
    fiscal_period: Mapped[str] = mapped_column(String(50))
    executive_summary: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(500))
    model: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(default=_now)

    metrics: Mapped[list["Metric"]] = relationship(order_by="Metric.id")
    risks: Mapped[list["Risk"]] = relationship(order_by="Risk.id")
    cashflow_items: Mapped[list["CashflowItem"]] = relationship(order_by="CashflowItem.id")


def _report_fk() -> Mapped[int]:
    return mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), index=True)


class Metric(Base):
    __tablename__ = "financial_metrics"
    __table_args__ = (Index("ix_metrics_category_period", "category", "fiscal_period"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = _report_fk()
    # Copied from the report so (category, fiscal_period) can be one index.
    fiscal_period: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(100))
    value: Mapped[float] = mapped_column(Double)
    unit: Mapped[str] = mapped_column(String(50))
    yoy_change_pct: Mapped[float | None] = mapped_column(Double)
    source_page: Mapped[int | None]


class Risk(Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (Index("ix_risks_category_period", "category", "fiscal_period"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = _report_fk()
    fiscal_period: Mapped[str] = mapped_column(String(50))
    category: Mapped[str] = mapped_column(String(100))
    severity: Mapped[str] = mapped_column(String(10))
    summary: Mapped[str] = mapped_column(Text)


class CashflowItem(Base):
    __tablename__ = "cashflow_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = _report_fk()
    label: Mapped[str] = mapped_column(String(200))
    amount: Mapped[float] = mapped_column(Double)
    direction: Mapped[str] = mapped_column(String(10))


class AnalysisUsage(Base):
    """One row per analysis attempt, for rate limiting. Holds hashes only."""

    __tablename__ = "analysis_usage"

    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(index=True)
    visitor_hash: Mapped[str] = mapped_column(String(64))
    ip_hash: Mapped[str] = mapped_column(String(64))


def new_report(data: ReportData, **fields) -> Report:
    period = data.fiscal_period
    return Report(
        **data.model_dump(exclude={"metrics", "risks", "cashflow_items"}),
        **fields,
        metrics=[Metric(fiscal_period=period, **m.model_dump()) for m in data.metrics],
        risks=[Risk(fiscal_period=period, **r.model_dump()) for r in data.risks],
        cashflow_items=[CashflowItem(**c.model_dump()) for c in data.cashflow_items],
    )


def get_url() -> str:
    return os.getenv("DATABASE_URL") or DEFAULT_URL


def connect_args(url: str) -> dict:
    if url.startswith("sqlite"):
        return {"check_same_thread": False}
    ca = os.getenv("DB_SSL_CA")
    if ca or os.getenv("DB_SSL", "").lower() == "true":
        # Verifies the certificate and hostname; DB_SSL_CA is only for a private CA.
        return {"ssl": ssl.create_default_context(cafile=ca or None)}
    return {}


@lru_cache
def get_engine():
    url = get_url()
    engine = create_engine(
        url,
        connect_args=connect_args(url),
        pool_pre_ping=True,
        pool_recycle=300,
        hide_parameters=True,  # keep document data out of error messages
    )
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    return engine


def reset_engine() -> None:
    if get_engine.cache_info().currsize:
        get_engine().dispose()
        get_engine.cache_clear()


def session() -> Session:
    return Session(get_engine())


def _alembic() -> Config:
    config = Config()
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    return config


def upgrade() -> None:
    command.upgrade(_alembic(), "head")


def downgrade() -> None:
    command.downgrade(_alembic(), "base")
