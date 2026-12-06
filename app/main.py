"""Kaffeekreis web app (FastAPI).

Run with:  uvicorn app.main:app --reload
"""
from __future__ import annotations

import os
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app import db
from app.matching import form_circles
from app.models import AREAS, DAYS, INTERESTS, TIMES, Registration, german_errors

BASE = Path(__file__).resolve().parent
ADMIN_TOKEN = os.environ.get("KAFFEEKREIS_ADMIN_TOKEN", "demo-admin")
WEEKDAYS_DE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Kaffeekreis", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")
templates.env.globals.update(INTERESTS=INTERESTS, DAYS=DAYS, AREAS=AREAS, TIMES=TIMES)


def page(request: Request, name: str, status_code: int = 200, **context):
    return templates.TemplateResponse(request, name, context, status_code=status_code)


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return page(request, "index.html")


# --- Registration -------------------------------------------------------------
@app.get("/anmelden", response_class=HTMLResponse)
def register_form(request: Request):
    return page(request, "register.html", form={}, errors=[])


@app.post("/anmelden", response_class=HTMLResponse)
def register(
    request: Request,
    first_name: str = Form(""),
    area: str = Form(""),
    interests: list[str] = Form([]),
    days: list[str] = Form([]),
    times: list[str] = Form([]),
    contact: str = Form(""),
    consent: str | None = Form(None),
):
    form = dict(first_name=first_name, area=area, interests=interests, days=days,
                times=times, contact=contact, consent=consent == "ja")
    try:
        reg = Registration(**form)
    except ValidationError as exc:
        return page(request, "register.html", status_code=400, form=form, errors=german_errors(exc))
    code = db.create_member(reg)
    return page(request, "registered.html", code=code, first_name=reg.first_name)


# --- My circle + daily check-in ----------------------------------------------
@app.get("/kreis", response_class=HTMLResponse)
def my_circle(request: Request, code: str = ""):
    if not code:
        return page(request, "code.html", target="/kreis", title="Meine Gruppe", error="")
    member = db.get_member(code)
    if member is None:
        return page(request, "code.html", status_code=404, target="/kreis", title="Meine Gruppe",
                    error="Diesen Code kennen wir nicht. Bitte prüfen Sie ihn.")
    circle = db.circle_for_member(member["id"])
    okay_today = set()
    if circle:
        okay_today = db.checked_in_ids([m["id"] for m in circle["members"]])
    return page(request, "circle.html", member=member, circle=circle, okay_today=okay_today,
                code=member["code"])


@app.post("/checkin", response_class=HTMLResponse)
def checkin(request: Request, code: str = Form("")):
    member = db.get_member(code)
    if member is None:
        return page(request, "code.html", status_code=404, target="/kreis", title="Meine Gruppe",
                    error="Diesen Code kennen wir nicht. Bitte prüfen Sie ihn.")
    first_time = db.check_in(member["id"])
    return page(request, "checked_in.html", member=member, first_time=first_time)


@app.post("/loeschen", response_class=HTMLResponse)
def delete(request: Request, code: str = Form("")):
    deleted = db.delete_member(code)
    return page(request, "deleted.html", deleted=deleted)


# --- Weekly events overview -------------------------------------------------
@app.get("/veranstaltungen", response_class=HTMLResponse)
def events(request: Request, interesse: str = ""):
    items = db.upcoming_events(interest=interesse if interesse in INTERESTS else "")
    by_day: OrderedDict[str, list[dict]] = OrderedDict()
    for e in items:
        d = date.fromisoformat(e["date"])
        label = f"{WEEKDAYS_DE[d.weekday()]}, {d.strftime('%d.%m.')}"
        by_day.setdefault(label, []).append(e)
    return page(request, "events.html", by_day=by_day, interesse=interesse)


# --- Organiser view -----------------------------------------------------------
def _authorised(token: str) -> bool:
    return bool(token) and token == ADMIN_TOKEN


@app.get("/admin", response_class=HTMLResponse)
def admin(request: Request, token: str = "", gebildet: int = -1):
    if not _authorised(token):
        return page(request, "code.html", status_code=403, target="/admin", title="Organisation",
                    error="" if not token else "Falscher Zugangscode.", field="token")
    return page(request, "admin.html", token=token, counts=db.counts(), circles=db.all_circles(),
                missing=db.missing_checkins(), formed=gebildet)


@app.post("/admin/gruppen-bilden")
def build_circles(token: str = Form("")):
    if not _authorised(token):
        return RedirectResponse("/admin", status_code=303)
    formed = db.save_circles(form_circles(db.unassigned_profiles()))
    return RedirectResponse(f"/admin?token={token}&gebildet={formed}", status_code=303)
