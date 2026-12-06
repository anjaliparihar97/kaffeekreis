from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app import db
from app.matching import form_circles
from app.models import Event, Registration, german_errors


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "test.db"
    db.init_db(p)
    return p


def reg(name="Anna", area="Nord", interests=("garten",), days=("mo",)):
    return Registration(first_name=name, area=area, interests=list(interests), days=list(days),
                        times=[], contact="", consent=True)


def test_registration_rejects_missing_consent_with_german_message():
    with pytest.raises(ValidationError) as exc:
        Registration(first_name="Anna", area="Nord", interests=["garten"], days=["mo"], consent=False)
    assert "Speicherung" in german_errors(exc.value)[0]


def test_registration_rejects_unknown_interest_and_empty_days():
    with pytest.raises(ValidationError) as exc:
        Registration(first_name="Anna", area="Nord", interests=["skydiving"], days=[], consent=True)
    messages = " ".join(german_errors(exc.value))
    assert "Interesse" in messages and "Tag" in messages


def test_create_member_returns_readable_code(path):
    code = db.create_member(reg(), path)
    assert len(code) == 6
    assert not set(code) & set("O0I1L")
    assert db.get_member(code.lower(), path)["first_name"] == "Anna"


def test_check_in_only_once_per_day(path):
    code = db.create_member(reg(), path)
    member = db.get_member(code, path)
    today = date(2026, 11, 24)
    assert db.check_in(member["id"], today, path) is True
    assert db.check_in(member["id"], today, path) is False
    assert db.checked_in_ids([member["id"]], today, path) == {member["id"]}


def test_circles_are_saved_and_missing_checkins_listed(path):
    codes = [db.create_member(reg(name=n), path) for n in ["Anna", "Bert", "Carla", "Dora"]]
    plans = form_circles(db.unassigned_profiles(path))
    assert db.save_circles(plans, path) == 1
    first = db.get_member(codes[0], path)
    circle = db.circle_for_member(first["id"], path)
    assert len(circle["members"]) == 4
    db.check_in(first["id"], date.today(), path)
    missing = {m["first_name"] for m in db.missing_checkins(date.today(), path)}
    assert missing == {"Bert", "Carla", "Dora"}
    assert db.unassigned_profiles(path) == []


def test_delete_member_removes_everything(path):
    code = db.create_member(reg(), path)
    member = db.get_member(code, path)
    db.check_in(member["id"], date.today(), path)
    assert db.delete_member(code, path) is True
    assert db.get_member(code, path) is None
    assert db.delete_member(code, path) is False


def test_upcoming_events_window_and_filter(path):
    today = date(2026, 11, 24)
    for offset, interests in [(0, ["garten"]), (3, ["karten"]), (10, ["garten"])]:
        db.add_event(Event(title=f"E{offset}", date=(today + timedelta(days=offset)).isoformat(),
                           place="Bibliothek", interests=interests), path)
    assert [e["title"] for e in db.upcoming_events(today, 7, "", path)] == ["E0", "E3"]
    assert [e["title"] for e in db.upcoming_events(today, 7, "garten", path)] == ["E0"]
