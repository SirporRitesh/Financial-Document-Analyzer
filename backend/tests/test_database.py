from sqlalchemy import func, inspect, select, text

from app import db, seed


def count(model):
    with db.session() as s:
        return s.scalar(select(func.count()).select_from(model))


def test_migrations_create_tables_indexes_foreign_keys_and_view():
    inspector = inspect(db.get_engine())

    assert {"reports", "financial_metrics", "risk_assessments", "cashflow_items",
            "analysis_usage"} <= set(inspector.get_table_names())
    assert "v_financial_analytics_summary" in inspector.get_view_names()
    indexes = {t: [i["column_names"] for i in inspector.get_indexes(t)]
               for t in ("reports", "financial_metrics", "risk_assessments")}
    assert ["company_name", "fiscal_period"] in indexes["reports"]
    assert ["category", "fiscal_period"] in indexes["financial_metrics"]
    assert ["category", "fiscal_period"] in indexes["risk_assessments"]
    for table in ("financial_metrics", "risk_assessments", "cashflow_items"):
        assert [f["referred_table"] for f in inspector.get_foreign_keys(table)] == ["reports"]


def test_migrations_reverse_cleanly():
    db.downgrade()

    inspector = inspect(db.get_engine())
    assert set(inspector.get_table_names()) <= {"alembic_version"}
    assert inspector.get_view_names() == []
    db.upgrade()


def test_models_and_migrations_agree():
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    with db.get_engine().connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), db.Base.metadata) == []


def test_seeding_twice_changes_nothing():
    assert seed.seed() == 4
    before = [count(m) for m in (db.Report, db.Metric, db.Risk, db.CashflowItem)]

    assert seed.seed() == 0
    assert [count(m) for m in (db.Report, db.Metric, db.Risk, db.CashflowItem)] == before


def test_demo_reports_cite_sec_filings_and_use_known_units():
    for report in seed.load():
        assert report["source_url"].startswith("https://www.sec.gov/Archives/")
        for metric in report["metrics"]:
            assert metric["unit"] in ("USD millions", "USD per share")


def test_deleting_a_report_removes_its_rows():
    seed.seed()
    with db.session() as s, s.begin():
        s.execute(text("DELETE FROM reports"))

    assert count(db.Metric) == count(db.Risk) == count(db.CashflowItem) == 0


def test_startup_migrates_and_seeds(client):
    db.downgrade()

    with client:
        assert len(client.get("/api/reports").json()["items"]) == 4


def test_mysql_urls_can_require_verified_tls(monkeypatch):
    url = "mysql+pymysql://u:p@db.example.test:4000/fintrack"
    assert db.connect_args(url) == {}

    monkeypatch.setenv("DB_SSL", "true")
    context = db.connect_args(url)["ssl"]

    assert context.check_hostname and context.verify_mode.name == "CERT_REQUIRED"
    assert db.connect_args("sqlite:///x.db") == {"check_same_thread": False}
