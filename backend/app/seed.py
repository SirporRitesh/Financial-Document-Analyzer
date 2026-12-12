"""Adds the public demo reports. Safe to run repeatedly: python -m app.seed"""
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import db
from app.schemas import ReportData

DATA = Path(__file__).with_name("seed_data.json")


def load() -> list[dict]:
    return json.loads(DATA.read_text(encoding="utf-8"))


def seed() -> int:
    """Insert the demo reports that are missing and return how many were added."""
    added = 0
    for item in load():
        item = dict(item)
        key, url = item.pop("demo_key"), item.pop("source_url")
        data = ReportData.model_validate(item)
        with db.session() as s:
            if s.scalar(select(db.Report.id).where(db.Report.demo_key == key)):
                continue
            s.add(db.new_report(data, demo_key=key, source_url=url, is_demo=True))
            try:
                s.commit()
            except IntegrityError:  # another process seeded it first
                continue
        added += 1
    return added


if __name__ == "__main__":
    db.upgrade()
    print(f"Added {seed()} demo report(s).")
