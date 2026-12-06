"""End-to-end tests of the web pages. Needs fastapi and httpx installed."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("KAFFEEKREIS_DB", str(tmp_path / "web.db"))
    from app.main import app
    with TestClient(app) as c:
        yield c


def register(client, name):
    return client.post("/anmelden", data={
        "first_name": name, "area": "Nord", "interests": ["garten", "lesen"],
        "days": ["mo", "mi"], "consent": "ja",
    })


def test_home_page(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Kaffeekreis" in r.text


def test_registration_errors_are_shown_in_german(client):
    r = client.post("/anmelden", data={"first_name": "", "area": "Nord"})
    assert r.status_code == 400
    assert "Bitte" in r.text


def test_full_flow_register_group_checkin(client):
    import re
    codes = []
    for name in ["Anna", "Bert", "Carla"]:
        r = register(client, name)
        assert r.status_code == 200
        codes.append(re.search(r'class="code-box"[^>]*>([A-Z0-9]{6})<', r.text).group(1))

    r = client.post("/admin/gruppen-bilden", data={"token": "demo-admin"})
    assert r.status_code == 200 and "1 neue Gruppe" in r.text

    r = client.get(f"/kreis?code={codes[0]}")
    assert "Bert" in r.text and "Carla" in r.text

    r = client.post("/checkin", data={"code": codes[0]})
    assert "Danke, Anna" in r.text


def test_admin_requires_token(client):
    assert client.get("/admin").status_code == 403
    assert client.get("/admin?token=wrong").status_code == 403
