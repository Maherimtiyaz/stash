"""The public home page and its email waitlist (app/landing.py, app/waitlist.py)."""
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.instagram import DryRunMessenger
from app.main import create_app
from app.reminders import DryRunMailer

ADMIN = {"Authorization": "Bearer " + "a" * 30}


@pytest.fixture
def app_(tmp_path):
    s = Settings(db_path=str(tmp_path / "w.db"), worker_enabled=False, secret_key="k" * 40, admin_token="a" * 30,
                 app_secret="meta-app-secret", verify_token="v" * 20, public_base_url="https://stash.example",
                 ig_username="stash")
    mailer = DryRunMailer()
    return create_app(s, DryRunMessenger(), mailer=mailer), mailer


def test_home_page_is_the_waitlist_with_a_strict_policy(app_):
    app, _ = app_
    r = TestClient(app).get("/")
    assert r.status_code == 200
    assert "Your saves, <span class='mark'>finally findable.</span>" in r.text
    assert "name='email'" in r.text and "@stash" in r.text
    assert "og:image' content='https://stash.example/og.png'" in r.text
    csp = r.headers["content-security-policy"]
    assert "default-src 'none'" in csp and "script" not in csp and "<script" not in r.text


def test_joining_gives_a_place_in_line_and_one_confirmation(app_):
    app, mailer = app_
    c = TestClient(app)
    r = c.post("/", data={"email": "Priya@Example.com ", "handle": "@Priya.Eats"})
    assert r.status_code == 200 and "#1" in r.text and "priya@example.com" in r.text
    assert r.headers["cache-control"] == "no-store"
    c.post("/", data={"email": "sam@example.com"})
    again = c.post("/", data={"email": "PRIYA@example.com"})
    assert "already on the list" in again.text and "#1" in again.text
    assert [m[0] for m in mailer.sent] == ["priya@example.com", "sam@example.com"]   # no second email
    assert "#1 in line" in mailer.sent[0][2]
    rows = c.get("/api/admin/signups", headers=ADMIN).json()
    assert [(x["email"], x["handle"], x["position"]) for x in rows] == [("priya@example.com", "priya.eats", 1),
                                                                         ("sam@example.com", "", 2)]


@pytest.mark.parametrize("email, handle, says", [
    ("not-an-email", "", "look right. Check it"),
    ("a@b", "", "look right. Check it"),
    ("ok@example.com", "bad handle!", "letters, numbers, dots and underscores"),
])
def test_mistakes_are_explained_and_kept(app_, email, handle, says):
    app, _ = app_
    r = TestClient(app).post("/", data={"email": email, "handle": handle})
    assert r.status_code == 400 and says in r.text and "role='alert'" in r.text


def test_what_people_type_is_escaped(app_):
    app, _ = app_
    r = TestClient(app).post("/", data={"email": "<script>alert(1)</script>"})
    assert "<script>alert" not in r.text and "&lt;script&gt;" in r.text


def test_bots_filling_the_hidden_field_are_dropped(app_):
    app, mailer = app_
    c = TestClient(app)
    r = c.post("/", data={"email": "bot@example.com", "website": "http://spam"}, follow_redirects=False)
    assert r.status_code == 303 and mailer.sent == []
    assert c.get("/api/admin/signups", headers=ADMIN).json() == []


def test_joining_is_rate_limited(app_):
    app, _ = app_
    c = TestClient(app)
    codes = [c.post("/", data={"email": f"p{i}@example.com"}).status_code for i in range(8)]
    assert codes[:6] == [200] * 6 and codes[6:] == [429, 429]


def test_admin_invites_by_email_and_the_link_works(app_):
    app, mailer = app_
    c = TestClient(app)
    c.post("/", data={"email": "priya@example.com"})
    sid = c.get("/api/admin/signups", headers=ADMIN).json()[0]["id"]
    assert c.post(f"/api/admin/signups/{sid}/invite").status_code == 401
    r = c.post(f"/api/admin/signups/{sid}/invite", headers=ADMIN).json()
    assert r["url"].startswith("https://stash.example/i/") and r["emailed"] is False   # dry-run mailer
    to, subject, text = mailer.sent[-1]
    assert to == "priya@example.com" and "invite is ready" in subject and r["url"] in text
    row = c.get("/api/admin/signups", headers=ADMIN).json()[0]
    assert row["invited_at"] and row["invite_code"] == r["code"]
    assert c.get(f"/i/{r['code']}").status_code == 200
    assert c.post("/api/admin/signups/999/invite", headers=ADMIN).status_code == 404


def test_share_image_is_served(app_):
    app, _ = app_
    r = TestClient(app).get("/og.png")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content[:8] == b"\x89PNG\r\n\x1a\n"
