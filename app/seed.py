"""Fill the database with example events and (optionally) example members.

Usage:
    python -m app.seed               # load events + 14 demo members
    python -m app.seed --no-members  # load only the events
    python -m app.seed --reset       # delete the database first
    python -m app.seed --if-empty    # only seed when the database has no events (used by Docker)

Events in data/events.json can use either "in_days": 3 (relative to today,
handy for demos) or "date": "2026-12-01" (real events).
"""
from __future__ import annotations

import argparse
import json
from datetime import date, timedelta

from app import db
from app.models import Event, Registration

DEMO_MEMBERS = [
    ("Anna", "Innenstadt", ["garten", "kochen", "lesen"], ["di", "do"]),
    ("Heinz", "Innenstadt", ["karten", "geschichte"], ["mo", "mi", "fr"]),
    ("Gisela", "Innenstadt", ["garten", "lesen"], ["di", "do", "sa"]),
    ("Werner", "Innenstadt", ["geschichte", "lesen", "karten"], ["mi", "fr"]),
    ("Ingrid", "Innenstadt", ["kochen", "garten", "handarbeit"], ["di", "do"]),
    ("Klaus", "Nord", ["spaziergang", "sport"], ["mo", "mi"]),
    ("Renate", "Nord", ["spaziergang", "musik"], ["mo", "mi", "fr"]),
    ("Helga", "Nord", ["sport", "spaziergang", "kochen"], ["mo", "mi"]),
    ("Dieter", "Nord", ["spaziergang", "geschichte"], ["mo", "do"]),
    ("Ursula", "Süd", ["karten", "musik"], ["fr", "sa"]),
    ("Manfred", "Süd", ["karten", "sprachen"], ["fr", "sa"]),
    ("Erika", "Süd", ["musik", "handarbeit", "karten"], ["fr"]),
    ("Brigitte", "West", ["handarbeit"], ["so"]),
    ("Horst", "Ost", ["sport"], ["sa"]),
]


def load_events(path=None) -> int:
    with open(db.ROOT / "data" / "events.json", encoding="utf-8") as f:
        raw = json.load(f)
    for item in raw:
        item = dict(item)
        if "in_days" in item:
            item["date"] = (date.today() + timedelta(days=int(item.pop("in_days")))).isoformat()
        db.add_event(Event(**item), path)
    return len(raw)


def load_members(path=None) -> int:
    for name, area, interests, days in DEMO_MEMBERS:
        reg = Registration(first_name=name, area=area, interests=interests, days=days,
                           times=["nachmittag"], contact="", consent=True)
        db.create_member(reg, path)
    return len(DEMO_MEMBERS)


def main() -> None:
    parser = argparse.ArgumentParser(description="Load example data into Kaffeekreis.")
    parser.add_argument("--reset", action="store_true", help="delete the database first")
    parser.add_argument("--no-members", action="store_true", help="do not create demo members")
    parser.add_argument("--if-empty", action="store_true", help="only seed if there are no events yet")
    args = parser.parse_args()

    if args.reset and db.db_path().exists():
        db.db_path().unlink()
    db.init_db()
    if args.if_empty and db.counts()["events"] > 0:
        print("Database already has data, nothing to do.")
        return

    print(f"Loaded {load_events()} events.")
    if not args.no_members:
        print(f"Created {load_members()} demo members (no groups yet - use the organiser page).")
    print(f"Database: {db.db_path()}")


if __name__ == "__main__":
    main()
