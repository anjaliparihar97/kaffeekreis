"""SQLite storage. Uses only Python's built-in sqlite3, so there is no server to install.

Privacy by design: only first names, district and choices are stored.
No home addresses. Contact details are never shown to other members.
"""
from __future__ import annotations

import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from app.matching import CirclePlan, Profile
from app.models import Event, Registration

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "kaffeekreis.db"

# Letters and digits that are easy to read aloud (no O/0, I/1/L).
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT    NOT NULL UNIQUE,
    first_name  TEXT    NOT NULL,
    area        TEXT    NOT NULL,
    interests   TEXT    NOT NULL,   -- JSON list
    days        TEXT    NOT NULL,   -- JSON list
    times       TEXT    NOT NULL,   -- JSON list
    contact     TEXT    NOT NULL DEFAULT '',
    consent_at  TEXT    NOT NULL,
    created_at  TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS circles (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL,
    meeting_day      TEXT NOT NULL,
    shared_interests TEXT NOT NULL,   -- JSON list
    area             TEXT NOT NULL,
    reasons          TEXT NOT NULL,   -- JSON list
    created_at       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS memberships (
    member_id INTEGER NOT NULL UNIQUE REFERENCES members(id) ON DELETE CASCADE,
    circle_id INTEGER NOT NULL REFERENCES circles(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS checkins (
    member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
    day       TEXT    NOT NULL,
    at        TEXT    NOT NULL,
    UNIQUE (member_id, day)
);
CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    date        TEXT NOT NULL,
    time        TEXT NOT NULL DEFAULT '',
    place       TEXT NOT NULL,
    area        TEXT NOT NULL DEFAULT '',
    interests   TEXT NOT NULL DEFAULT '[]',
    cost        TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT ''
);
"""


def db_path() -> Path:
    return Path(os.environ.get("KAFFEEKREIS_DB", DEFAULT_DB))


@contextmanager
def connect(path: Path | None = None):
    path = Path(path or db_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(path: Path | None = None) -> None:
    with connect(path) as conn:
        conn.executescript(SCHEMA)


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def normalise_code(code: str) -> str:
    return "".join(ch for ch in (code or "").upper() if ch.isalnum())


# --- Members -----------------------------------------------------------------
def create_member(reg: Registration, path: Path | None = None) -> str:
    """Store a new member and return their personal 6-character code."""
    with connect(path) as conn:
        while True:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
            if not conn.execute("SELECT 1 FROM members WHERE code = ?", (code,)).fetchone():
                break
        now = _now()
        conn.execute(
            "INSERT INTO members (code, first_name, area, interests, days, times, contact, consent_at, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (code, reg.first_name, reg.area, json.dumps(reg.interests), json.dumps(reg.days),
             json.dumps(reg.times), reg.contact, now, now),
        )
    return code


def get_member(code: str, path: Path | None = None) -> sqlite3.Row | None:
    with connect(path) as conn:
        return conn.execute("SELECT * FROM members WHERE code = ?", (normalise_code(code),)).fetchone()


def delete_member(code: str, path: Path | None = None) -> bool:
    """Delete a member and everything linked to them (GDPR: right to erasure)."""
    with connect(path) as conn:
        cur = conn.execute("DELETE FROM members WHERE code = ?", (normalise_code(code),))
        return cur.rowcount > 0


def unassigned_profiles(path: Path | None = None) -> list[Profile]:
    with connect(path) as conn:
        rows = conn.execute(
            "SELECT * FROM members WHERE id NOT IN (SELECT member_id FROM memberships) ORDER BY id"
        ).fetchall()
    return [
        Profile(r["id"], r["first_name"], r["area"],
                frozenset(json.loads(r["interests"])), frozenset(json.loads(r["days"])))
        for r in rows
    ]


# --- Circles -----------------------------------------------------------------
def save_circles(plans: list[CirclePlan], path: Path | None = None) -> int:
    with connect(path) as conn:
        for plan in plans:
            cur = conn.execute(
                "INSERT INTO circles (name, meeting_day, shared_interests, area, reasons, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (plan.name, plan.meeting_day, json.dumps(plan.shared_interests), plan.area,
                 json.dumps(plan.reasons, ensure_ascii=False), _now()),
            )
            conn.executemany(
                "INSERT INTO memberships (member_id, circle_id) VALUES (?, ?)",
                [(mid, cur.lastrowid) for mid in plan.member_ids],
            )
    return len(plans)


def circle_for_member(member_id: int, path: Path | None = None) -> dict | None:
    with connect(path) as conn:
        circle = conn.execute(
            "SELECT c.* FROM circles c JOIN memberships m ON m.circle_id = c.id WHERE m.member_id = ?",
            (member_id,),
        ).fetchone()
        if circle is None:
            return None
        members = conn.execute(
            "SELECT mb.id, mb.first_name, mb.area FROM members mb"
            " JOIN memberships m ON m.member_id = mb.id WHERE m.circle_id = ? ORDER BY mb.first_name",
            (circle["id"],),
        ).fetchall()
    return {
        "id": circle["id"],
        "name": circle["name"],
        "meeting_day": circle["meeting_day"],
        "shared_interests": json.loads(circle["shared_interests"]),
        "area": circle["area"],
        "reasons": json.loads(circle["reasons"]),
        "members": [dict(m) for m in members],
    }


def all_circles(path: Path | None = None) -> list[dict]:
    with connect(path) as conn:
        rows = conn.execute(
            "SELECT c.*, COUNT(m.member_id) AS size FROM circles c"
            " LEFT JOIN memberships m ON m.circle_id = c.id GROUP BY c.id ORDER BY c.id"
        ).fetchall()
    return [dict(r) | {"reasons": json.loads(r["reasons"])} for r in rows]


# --- Daily check-in ----------------------------------------------------------
def check_in(member_id: int, day: date | None = None, path: Path | None = None) -> bool:
    """Record "I'm okay today". Returns False if already checked in today."""
    day = day or date.today()
    with connect(path) as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO checkins (member_id, day, at) VALUES (?, ?, ?)",
            (member_id, day.isoformat(), _now()),
        )
        return cur.rowcount > 0


def checked_in_ids(member_ids: list[int], day: date | None = None, path: Path | None = None) -> set[int]:
    if not member_ids:
        return set()
    day = day or date.today()
    marks = ",".join("?" * len(member_ids))
    with connect(path) as conn:
        rows = conn.execute(
            f"SELECT member_id FROM checkins WHERE day = ? AND member_id IN ({marks})",
            (day.isoformat(), *member_ids),
        ).fetchall()
    return {r["member_id"] for r in rows}


def missing_checkins(day: date | None = None, path: Path | None = None) -> list[dict]:
    """Members in a circle who have not checked in today (for organisers)."""
    day = day or date.today()
    with connect(path) as conn:
        rows = conn.execute(
            "SELECT mb.first_name, mb.contact, c.name AS circle FROM members mb"
            " JOIN memberships m ON m.member_id = mb.id JOIN circles c ON c.id = m.circle_id"
            " WHERE mb.id NOT IN (SELECT member_id FROM checkins WHERE day = ?)"
            " ORDER BY c.name, mb.first_name",
            (day.isoformat(),),
        ).fetchall()
    return [dict(r) for r in rows]


# --- Events ------------------------------------------------------------------
def add_event(event: Event, path: Path | None = None) -> None:
    with connect(path) as conn:
        conn.execute(
            "INSERT INTO events (title, date, time, place, area, interests, cost, description)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (event.title, event.date, event.time, event.place, event.area,
             json.dumps(event.interests), event.cost, event.description),
        )


def upcoming_events(start: date | None = None, days: int = 7, interest: str = "",
                    path: Path | None = None) -> list[dict]:
    start = start or date.today()
    end = start + timedelta(days=days - 1)
    with connect(path) as conn:
        rows = conn.execute(
            "SELECT * FROM events WHERE date BETWEEN ? AND ? ORDER BY date, time, title",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
    events = [dict(r) | {"interests": json.loads(r["interests"])} for r in rows]
    if interest:
        events = [e for e in events if interest in e["interests"]]
    return events


def counts(path: Path | None = None) -> dict[str, int]:
    with connect(path) as conn:
        q = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
        return {
            "members": q("SELECT COUNT(*) FROM members"),
            "unassigned": q("SELECT COUNT(*) FROM members WHERE id NOT IN (SELECT member_id FROM memberships)"),
            "circles": q("SELECT COUNT(*) FROM circles"),
            "events": q("SELECT COUNT(*) FROM events"),
        }
