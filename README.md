# ☕ Kaffeekreis – bringing older neighbours together

Loneliness is one of the biggest risks for older people's health. **Kaffeekreis** helps
seniors find **small local groups (3–6 people)** who share their interests and free time,
see **what's on near them this week**, and give their group a simple daily
**"I'm okay today"** sign.

The interface is in German, with large text, high contrast and as few steps as possible.

## Features

| Feature | What it does |
|---|---|
| **Easy registration** | First name, district, interests and free days. No address, no password. Each person gets a short, easy-to-read personal code (e.g. `K7MP4Q`). |
| **Explainable matching** | Forms small circles of people who share at least one free weekday, similar interests and ideally the same district. Every circle shows *why* it was formed. |
| **Weekly events overview** | Local activities for the next 7 days, filterable by interest, with a print-friendly layout. |
| **Daily check-in** | One big button: "Heute geht es mir gut". The circle sees who has checked in; organisers see who hasn't yet, so they can call. |
| **Organiser page** | Statistics, one click to form new circles, and today's missing check-ins. |
| **Privacy by design** | No home addresses, first names only, contact details visible only to organisers, consent stored, and members can delete all their data themselves (GDPR right to erasure). |

## How the matching works

`app/matching.py` is plain Python, so it is easy to test and explain:

1. Two people can only be in a circle if they share **at least one free weekday**, and the whole circle must share one day.
2. Similarity = `0.5 × shared interests + 0.3 × same district + 0.2 × shared days` (each from 0 to 1).
3. Circles are built greedily, **starting with the hardest-to-place person**, so people with few matches are not left over.
4. People who don't fit anywhere yet simply **wait** until more people register.

## Tech stack

- **FastAPI** web app with **Jinja2** templates (server-rendered, works without JavaScript)
- **Pydantic** for validating registrations, with friendly German error messages
- **SQLite** via Python's built-in `sqlite3` (no database server to install)
- **pytest** tests for matching, storage and the web pages
- **Docker** for one-command deployment

```
kaffeekreis/
├── app/
│   ├── main.py        # FastAPI routes (pages and forms)
│   ├── models.py      # choices (interests, districts, days) + Pydantic models
│   ├── matching.py    # circle-forming algorithm (pure Python)
│   ├── db.py          # SQLite storage
│   ├── seed.py        # loads example events and demo members
│   ├── templates/     # HTML pages
│   └── static/        # stylesheet (large, high-contrast, print-friendly)
├── data/events.json   # example events (edit or replace with real ones)
├── tests/             # pytest tests
├── Dockerfile
└── requirements.txt
```

## Run it on your computer

You need **Python 3.11 or newer**.

**1. Open a terminal in the project folder**

**2. Create a virtual environment and install the packages**

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

**3. Load the example data** (10 events this week and 14 demo members)
```bash
python -m app.seed
```

**4. Start the app**
```bash
uvicorn app.main:app --reload
```
Open **http://127.0.0.1:8000** in your browser.

**5. Try it out**
1. Open **http://127.0.0.1:8000/admin**, enter the organiser code `demo-admin`, and click **"Gruppen jetzt bilden"**. Three circles are formed from the demo members.
2. Click **"Anmelden"** and register yourself. Note the code you get.
3. Go to **"Meine Gruppe"**, enter your code, and press **"Heute geht es mir gut"**.
4. Look at **"Veranstaltungen"** and try the interest filter and the print button.

To start again with a fresh database: `python -m app.seed --reset`

## Run the tests

```bash
pytest
```

## Run with Docker

```bash
docker build -t kaffeekreis .
docker run -p 8000:8000 -e KAFFEEKREIS_ADMIN_TOKEN=choose-a-secret kaffeekreis
```

## Settings

| Environment variable | Default | Meaning |
|---|---|---|
| `KAFFEEKREIS_ADMIN_TOKEN` | `demo-admin` | Code for the organiser page. **Change it** for anything beyond a local demo. |
| `KAFFEEKREIS_DB` | `data/kaffeekreis.db` | Where the SQLite database is stored. |

To use the app in your own town, edit the districts and interests in `app/models.py`
and put real events into `data/events.json` (use `"date": "2026-12-01"` instead of `"in_days"`).

## Limitations of this first version

This is a prototype, not yet ready for real personal data:

- The personal code is a convenience, not real authentication. Next step: a one-time login code by SMS or e-mail.
- The organiser code is passed in the page address. Next step: a proper login with sessions.
- Events are loaded from a file. Next step: collecting them automatically from public event pages.
- The example events, places and members are invented demo data.

## Roadmap

- [ ] Talk to 5–10 older people and a local senior centre, and adapt the design to their feedback
- [ ] Login by one-time code (SMS / e-mail)
- [ ] Automatic event collection from public calendars, cleaned up with an LLM and Pydantic structured outputs
- [ ] Weekly digest by e-mail and as a printable PDF
- [ ] Gentle message to a buddy or family member (with consent) when someone hasn't checked in
- [ ] Voice assistant: "Is there something for walking this week?"
