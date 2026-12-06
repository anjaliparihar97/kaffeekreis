"""Shared constants and Pydantic models.

Everything a user can choose (interests, districts, days) is defined here,
so the app can be adapted to another town by editing this one file.
"""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

# --- Choices shown in the registration form ---------------------------------
# key -> German label shown to users
INTERESTS: dict[str, str] = {
    "garten": "Garten",
    "spaziergang": "Spazierengehen",
    "karten": "Karten- und Brettspiele",
    "kochen": "Kochen und Backen",
    "handarbeit": "Handarbeit",
    "musik": "Musik und Singen",
    "geschichte": "Geschichte und Heimat",
    "lesen": "Lesen",
    "sport": "Leichter Sport",
    "sprachen": "Sprachen und Gespräche",
}

# Districts of the town. Change these for your own town.
AREAS: list[str] = ["Innenstadt", "Nord", "Süd", "Ost", "West"]

# Weekdays in order (used to pick the earliest common meeting day).
DAYS: dict[str, str] = {
    "mo": "Montag",
    "di": "Dienstag",
    "mi": "Mittwoch",
    "do": "Donnerstag",
    "fr": "Freitag",
    "sa": "Samstag",
    "so": "Sonntag",
}

TIMES: dict[str, str] = {"vormittag": "Vormittag", "nachmittag": "Nachmittag"}


class Registration(BaseModel):
    """Validated data from the registration form."""

    first_name: str = Field(min_length=1, max_length=40)
    area: str
    interests: list[str]
    days: list[str]
    times: list[str] = []
    contact: str = Field(default="", max_length=80)
    consent: bool

    @field_validator("first_name", "contact", mode="before")
    @classmethod
    def strip_text(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v

    @field_validator("first_name")
    @classmethod
    def name_present(cls, v: str) -> str:
        if not v:
            raise ValueError("Bitte geben Sie Ihren Vornamen ein.")
        return v

    @field_validator("area")
    @classmethod
    def known_area(cls, v: str) -> str:
        if v not in AREAS:
            raise ValueError("Bitte wählen Sie Ihren Stadtteil.")
        return v

    @field_validator("interests")
    @classmethod
    def known_interests(cls, v: list[str]) -> list[str]:
        v = [i for i in v if i in INTERESTS]
        if not v:
            raise ValueError("Bitte wählen Sie mindestens ein Interesse.")
        return sorted(set(v))

    @field_validator("days")
    @classmethod
    def known_days(cls, v: list[str]) -> list[str]:
        v = [d for d in v if d in DAYS]
        if not v:
            raise ValueError("Bitte wählen Sie mindestens einen Tag, an dem Sie Zeit haben.")
        return [d for d in DAYS if d in v]  # keep weekday order

    @field_validator("times")
    @classmethod
    def known_times(cls, v: list[str]) -> list[str]:
        return [t for t in TIMES if t in v]

    @field_validator("consent")
    @classmethod
    def consent_given(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Bitte stimmen Sie der Speicherung Ihrer Angaben zu.")
        return v


class Event(BaseModel):
    """One local activity shown in the weekly overview."""

    title: str = Field(min_length=1, max_length=120)
    date: str  # ISO date, e.g. 2026-11-30
    time: str = ""  # e.g. "14:30"
    place: str
    area: str = ""
    interests: list[str] = []
    cost: str = "kostenlos"
    description: str = ""


def german_errors(exc: Exception) -> list[str]:
    """Turn a Pydantic ValidationError into short German messages."""
    messages = []
    for err in getattr(exc, "errors", lambda: [])():
        msg = str(err.get("msg", ""))
        msg = msg.removeprefix("Value error, ")
        if err.get("type") in {"string_too_short", "missing"} and err.get("loc", [""])[0] == "first_name":
            msg = "Bitte geben Sie Ihren Vornamen ein."
        elif err.get("type") == "string_too_long":
            msg = "Eine Angabe ist zu lang. Bitte kürzen Sie sie."
        messages.append(msg)
    return messages or ["Bitte prüfen Sie Ihre Angaben."]
