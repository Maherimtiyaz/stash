"""The waitlist service, tested on its own: no product code is imported anywhere here."""
import ast
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from tests.pg import fresh_db
from waitlist_service.app import create_app
from waitlist_service.config import Settings
from waitlist_service.outside import CoreInvites, DryRunMailer

ADMIN = {"Authorization": "Bearer " + "w" * 30}
SERVICE = Path(__file__).resolve().parents[1] / "waitlist_service"


class FakeCore:
    """Stands in for the product's POST /api/admin/invites and checks it's called as the product expects."""

    def __init__(self, status=200):
        self.calls, self.status = [], status

    def handler(self, req: httpx.Request) -> httpx.Response:
        assert req.method == "POST" and req.url.path == "/api/admin/invites"
        self.calls.append((req.headers["authorization"], json.loads(req.content)))
        if self.status != 200:
            return httpx.Response(self.status, json={"detail": "admin token required"})
        return httpx.Response(200, json={"code": "ABCD2345", "url": "https://stash.example/i/ABCD2345"})


@pytest.fixture
def svc(tmp_path):
    def make(core=None, **kw):
        s = Settings(database_url=fresh_db(), public_url="https://stash.example", admin_token="w" * 30,
                     core_url="http://core:8000" if core else "", core_admin_token="core-admin", **kw)
        mailer = DryRunMailer()
        invites = CoreInvites(s.core_url, s.core_admin_token, httpx.Client(transport=httpx.MockTransport(core.handler))) if core else None
        return TestClient(create_app(s, mailer=mailer, invites=invites)), mailer
    return make


def test_no_product_code_is_imported():
    for f in SERVICE.rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else []
            assert not any(n == "app" or n.startswith("app.") for n in names), f"{f.name} imports the product"


def test_home_page_with_a_strict_policy(svc):
    c, _ = svc()
    r = c.get("/")
    assert r.status_code == 200 and "finally findable." in r.text and "name='email'" in r.text
    assert "og:image' content='https://stash.example/og.png'" in r.text
    csp = r.headers["content-security-policy"]
    assert "default-src 'none'" in csp and "script" not in csp and "<script" not in r.text


def test_joining_gives_a_place_in_line_and_one_confirmation(svc):
    c, mailer = svc()
    r = c.post("/", data={"email": "Priya@Example.com ", "handle": "@Priya.Eats"})
    assert r.status_code == 200 and "#1" in r.text and r.headers["cache-control"] == "no-store"
    c.post("/", data={"email": "sam@example.com"})
    again = c.post("/", data={"email": "PRIYA@example.com"})
    assert "already on the list" in again.text and "#1" in again.text
    assert [m[0] for m in mailer.sent] == ["priya@example.com", "sam@example.com"]
    rows = c.get("/waitlist/api/signups", headers=ADMIN).json()["signups"]
    assert [(x["email"], x["handle"], x["position"]) for x in rows] == [("priya@example.com", "priya.eats", 1),
                                                                         ("sam@example.com", "", 2)]


@pytest.mark.parametrize("email, handle, says", [
    ("not-an-email", "", "look right. Check it"),
    ("a@b", "", "look right. Check it"),
    ("ok@example.com", "bad handle!", "letters, numbers, dots and underscores"),
])
def test_mistakes_are_explained(svc, email, handle, says):
    c, _ = svc()
    r = c.post("/", data={"email": email, "handle": handle})
    assert r.status_code == 400 and says in r.text and "role='alert'" in r.text


def test_what_people_type_is_escaped(svc):
    c, _ = svc()
    r = c.post("/", data={"email": "<script>alert(1)</script>"})
    assert "<script>alert" not in r.text and "&lt;script&gt;" in r.text


def test_bots_are_dropped_and_joining_is_rate_limited(svc):
    c, mailer = svc()
    assert c.post("/", data={"email": "bot@example.com", "website": "x"}, follow_redirects=False).status_code == 303
    codes = [c.post("/", data={"email": f"p{i}@example.com"}).status_code for i in range(7)]
    assert codes == [200] * 5 + [429, 429] or codes == [200] * 6 + [429]   # the bot's try counts too
    assert all(m[0] != "bot@example.com" for m in mailer.sent)


def test_invite_asks_the_product_then_emails_the_link(svc):
    core = FakeCore()
    c, mailer = svc(core)
    c.post("/", data={"email": "priya@example.com"})
    sid = c.get("/waitlist/api/signups", headers=ADMIN).json()["signups"][0]["id"]
    assert c.post(f"/waitlist/api/signups/{sid}/invite").status_code == 401
    r = c.post(f"/waitlist/api/signups/{sid}/invite", headers=ADMIN).json()
    assert r == {"url": "https://stash.example/i/ABCD2345", "emailed": False}       # dry-run mailer
    assert core.calls == [("Bearer core-admin", {"note": "waitlist: priya@example.com", "max_uses": 1, "expires_in_days": 14})]
    assert mailer.sent[-1][0] == "priya@example.com" and r["url"] in mailer.sent[-1][2]
    assert c.get("/waitlist/api/signups", headers=ADMIN).json()["signups"][0]["invited_at"]


def test_invite_failures_are_clear(svc):
    c, _ = svc()                                    # no product configured
    c.post("/", data={"email": "a@example.com"})
    assert c.post("/waitlist/api/signups/1/invite", headers=ADMIN).status_code == 409
    c2, _ = svc(FakeCore(status=401))               # a separate app with its own fresh database
    c2.post("/", data={"email": "a@example.com"})
    assert c2.post("/waitlist/api/signups/1/invite", headers=ADMIN).status_code == 502
    assert c2.post("/waitlist/api/signups/99/invite", headers=ADMIN).status_code == 404


def test_invited_people_are_forgotten_after_the_retention_period(svc):
    c, _ = svc(FakeCore())
    store = c.app.state.store
    for e in ("a@example.com", "b@example.com"):
        c.post("/", data={"email": e})
    c.post("/waitlist/api/signups/1/invite", headers=ADMIN)
    assert store.forget(90) == 0
    with store.tx() as db:
        db.execute("UPDATE signups SET invited_at = '2020-01-01T00:00:00+00:00' WHERE id = 1")
    assert store.forget(90) == 1
    assert [x["email"] for x in store.list()] == ["b@example.com"]       # never-invited people stay


def test_admin_page_and_script(svc):
    c, _ = svc()
    page = c.get("/waitlist/admin")
    assert page.status_code == 200 and "script-src 'self'" in page.headers["content-security-policy"]
    assert c.get("/waitlist/admin.js").headers["content-type"].startswith("text/javascript")
    assert c.get("/waitlist/api/signups").status_code == 401


def test_share_image_and_health(svc):
    c, _ = svc()
    assert c.get("/og.png").content[:8] == b"\x89PNG\r\n\x1a\n"
    assert c.get("/waitlist/healthz").json() == {"ok": True, "database": "ok", "email": False, "invites": False}


def test_production_refuses_unsafe_settings(tmp_path):
    with pytest.raises(RuntimeError, match="WAITLIST_PUBLIC_URL"):
        create_app(Settings(database_url=fresh_db(), env="production", public_url="http://x"))
    with pytest.raises(RuntimeError, match="WAITLIST_CORE_ADMIN_TOKEN"):
        create_app(Settings(database_url=fresh_db(), env="production", public_url="https://x", core_url="http://core"))


def test_settings_come_only_from_waitlist_variables(monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "the-products-token")
    monkeypatch.setenv("SMTP_HOST", "smtp.product.example")
    monkeypatch.setenv("WAITLIST_SMTP_HOST", "smtp.waitlist.example")
    s = Settings.from_env()
    assert s.admin_token == "" and s.smtp_host == "smtp.waitlist.example"


def test_health_fails_when_the_database_is_down_and_errors_alert(svc):
    calls = []
    c, _ = svc()
    alerts = c.app.state.alerts
    alerts.url = "https://ntfy.sh/stash-waitlist-test"
    alerts.client = httpx.Client(transport=httpx.MockTransport(lambda r: calls.append(r) or httpx.Response(200)))
    c.app.state.store.close()                     # the database goes away
    r = c.get("/waitlist/healthz")
    assert r.status_code == 503 and r.json()["database"] == "down"
    assert alerts.sent == ["waitlist database can't be reached"] and calls[0].headers["title"] == "Stash waitlist"
    c.get("/waitlist/healthz")                    # the same problem again within 30 minutes: no second alert
    assert len(alerts.sent) == 1
