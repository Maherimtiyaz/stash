"""Monitoring: health checks, alerts (throttled, redacted), the crash catcher and the watchdog."""
import json
import logging
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from app import monitor
from app.config import Settings
from app.instagram import DryRunMessenger
from app.main import create_app
from tests.pg import fresh_db

ADMIN = {"Authorization": "Bearer " + "a" * 30}


class Hook:
    """A fake webhook that records what it was sent."""
    def __init__(self):
        self.calls = []

    def client(self):
        def handler(req: httpx.Request):
            self.calls.append((str(req.url), dict(req.headers), req.content.decode()))
            return httpx.Response(200)
        return httpx.Client(transport=httpx.MockTransport(handler))


class Mail:
    configured = True

    def __init__(self):
        self.sent = []

    def send(self, to, subject, text):
        self.sent.append((to, subject, text))


def test_alerts_never_carry_personal_details():
    text = monitor.redact("send to 1790000000000001 failed for priya@example.com with token s_AbCdEf1234567890xyz")
    assert "1790000000000001" not in text and "priya@" not in text and "s_AbCd" not in text
    assert text.count("<id>") == 1 and "<email>" in text and "<secret>" in text


@pytest.mark.parametrize("url, check", [
    ("https://ntfy.sh/stash-alerts-x1", lambda h, b: h["title"] == "Stash: Replies are stuck" and h["priority"] == "high" and b == "details"),
    ("https://discord.com/api/webhooks/1/abc", lambda h, b: json.loads(b)["content"].startswith("**Stash: Replies are stuck**")),
    ("https://hooks.slack.com/services/T/B/x", lambda h, b: json.loads(b)["text"].startswith("*Stash: Replies are stuck*")),
    ("https://example.com/hook", lambda h, b: json.loads(b) == {"title": "Stash: Replies are stuck", "text": "details"}),
])
def test_webhook_formats(url, check):
    hook = Hook()
    a = monitor.Alerter(url, client=hook.client(), background=False)
    assert a.alert("k", "Replies are stuck", "details")
    (_, headers, body), = hook.calls
    assert check(headers, body)


def test_the_same_problem_alerts_once_then_counts_repeats():
    hook, mail = Hook(), Mail()
    a = monitor.Alerter("https://example.com/hook", mail, "me@example.com", every_minutes=30, client=hook.client(), background=False)
    assert a.alert("db", "Database down") and not a.alert("db", "Database down") and not a.alert("db", "Database down")
    assert a.alert("other", "Something else")
    assert len(hook.calls) == 2 and len(mail.sent) == 2 and mail.sent[0][0] == "me@example.com"
    a.last["db"] = time.monotonic() - 31 * 60            # half an hour later
    assert a.alert("db", "Database down")
    assert "(and 2 more like this since the last alert)" in json.loads(hook.calls[-1][2])["text"]
    assert len(a.recent) == 5                              # the admin page sees every one


def test_no_channel_means_log_only():
    a = monitor.Alerter(background=False)
    assert not a.configured and not a.alert("k", "x") and a.recent


def test_error_logs_become_redacted_alerts():
    hook = Hook()
    a = monitor.Alerter("https://example.com/hook", client=hook.client(), background=False)
    logger = logging.getLogger("stash.testing")
    handler = monitor.AlertHandler(a)
    logger.addHandler(handler)
    try:
        logger.warning("just a warning")                    # not an alert
        try:
            1 / 0
        except ZeroDivisionError:
            logger.exception("reminder for %s failed", "priya@example.com")
        logging.getLogger("stash.monitor").error("about alerting itself")   # never loops
    finally:
        logger.removeHandler(handler)
    assert len(hook.calls) == 1
    title = json.loads(hook.calls[0][2])["title"]
    assert title == "Stash: reminder for <email> failed (ZeroDivisionError)"


@pytest.fixture
def app_():
    s = Settings(database_url=fresh_db(), worker_enabled=True, admin_token="a" * 30, public_base_url="http://test")
    app = create_app(s, DryRunMessenger())           # no lifespan: the worker thread isn't started
    hook = Hook()
    app.state.alerter.url, app.state.alerter.client, app.state.alerter._q = "https://example.com/hook", hook.client(), None
    return app, TestClient(app, raise_server_exceptions=False), hook


def old(minutes=20):
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat(timespec="seconds")


def test_healthz_is_200_when_all_is_well(app_):
    _, c, _ = app_
    r = c.get("/healthz")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["checks"] == {"database": "ok", "messages": "ok", "reminders": "ok", "worker": "ok"}


def test_healthz_is_503_and_names_what_is_wrong(app_):
    app, c, _ = app_
    with app.state.db.tx() as db:
        db.execute("INSERT INTO outbox(igsid, text, created_at) VALUES ('1', 'hi', %s)", (old(),))
    app.state.worker.last_tick -= 600                      # no tick for 10 minutes
    r = c.get("/healthz")
    assert r.status_code == 503 and r.json()["ok"] is False
    assert r.json()["checks"]["messages"] == "stuck" and r.json()["checks"]["worker"] == "stalled"


def test_late_reminders_and_expiring_token_are_reported(app_):
    app, _, _ = app_

    class Keeper:
        def status(self):
            return {"days_left": 4}
    with app.state.db.tx() as db:
        db.execute("INSERT INTO invites(code, created_at) VALUES ('I', 'x')")
        uid = db.execute("INSERT INTO users(name, invite_code, created_at) VALUES ('a', 'I', 'x') RETURNING id").fetchone()[0]
        db.execute("INSERT INTO saves(user_id, mid, kind, item_key, created_at, remind_at) VALUES (%s, 'm', 'reel', 'k', 'x', %s)", (uid, old()))
    report = monitor.health(app.state.db, None, Keeper())
    assert report["checks"]["reminders"] == "late" and report["checks"]["instagram_token"] == "expiring"


def test_database_down_is_reported():
    class Broken:
        def connect(self):
            raise ConnectionError("no route to host")
    assert monitor.health(Broken(), worker_enabled=False) == {"ok": False, "checks": {"database": "down", "worker": "off"}}


def test_watchdog_alerts_on_problems_once(app_):
    app, _, hook = app_
    with app.state.db.tx() as db:
        db.execute("INSERT INTO outbox(igsid, text, created_at) VALUES ('1', 'hi', %s)", (old(),))
    app.state.worker.watchdog()
    app.state.worker.watchdog()
    titles = [json.loads(b)["title"] for _, _, b in hook.calls]
    assert titles == ["Stash: Replies to Instagram are stuck (pending for over 15 minutes)"]


def test_crashes_are_caught_and_alerted(app_):
    app, c, hook = app_
    app.add_api_route("/boom/{n}", lambda n: 1 / 0)
    assert c.get("/boom/7").status_code == 500
    assert json.loads(hook.calls[-1][2])["title"] == "Stash: unhandled error on GET /boom/{n} (ZeroDivisionError)"


def test_admin_sees_health_and_can_send_a_test(app_):
    app, c, hook = app_
    h = c.get("/api/admin/health", headers=ADMIN).json()
    assert h["ok"] and h["alerts"]["configured"] and h["recent"] == []
    assert c.post("/api/admin/alerts/test", headers=ADMIN).json() == {"sent": True}
    assert "Test alert" in hook.calls[-1][2]
    assert c.get("/api/admin/health").status_code == 401
    app.state.alerter.url = ""
    assert c.post("/api/admin/alerts/test", headers=ADMIN).status_code == 409
