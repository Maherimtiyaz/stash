"""Automatic Instagram token refresh (app/tokens.py)."""
import logging
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.config import Settings
from app.db import Database
from app.instagram import GraphMessenger
from app.main import create_app
from app.tokens import REFRESH_URL, TokenKeeper
from app.worker import Worker
from fastapi.testclient import TestClient
from tests.pg import fresh_db  # noqa: E402


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.t

    def skip(self, **kw):
        self.t += timedelta(**kw)


class FakeInstagram:
    """Answers the refresh endpoint with tok-1, tok-2… and records what it was sent."""

    def __init__(self):
        self.calls, self.sent, self.fail = [], [], None

    def handler(self, req: httpx.Request) -> httpx.Response:
        if str(req.url).startswith(REFRESH_URL):
            self.calls.append(dict(req.url.params))
            if self.fail:
                return httpx.Response(400, json={"error": {"message": self.fail, "code": 190}})
            return httpx.Response(200, json={"access_token": f"tok-{len(self.calls)}", "token_type": "bearer",
                                             "expires_in": 5184000})
        self.sent.append(req.headers["authorization"])
        return httpx.Response(200, json={"message_id": "m1"})

    def client(self):
        return httpx.Client(transport=httpx.MockTransport(self.handler))


@pytest.fixture
def setup(tmp_path):
    db, clock, ig = Database(fresh_db()), Clock(), FakeInstagram()
    return db, clock, ig


def keeper(db, clock, ig, env="env-token"):
    return TokenKeeper(db, env, client=ig.client(), clock=clock)


def test_starts_with_the_pasted_token_and_waits_a_week(setup):
    db, clock, ig = setup
    k = keeper(db, clock, ig)
    assert k.current() == "env-token" and not k.due()
    clock.skip(days=6, hours=23)
    assert not k.due()
    clock.skip(hours=2)
    assert k.due()


def test_refresh_swaps_the_token_and_sends_use_it(setup):
    db, clock, ig = setup
    k = keeper(db, clock, ig)
    m = GraphMessenger(k.current, "v21.0", client=ig.client())
    m.send_text("123", "hi")
    clock.skip(days=8)
    assert k.refresh() is True
    assert ig.calls == [{"grant_type": "ig_refresh_token", "access_token": "env-token"}]
    m.send_text("123", "hi again")
    assert ig.sent == ["Bearer env-token", "Bearer tok-1"]
    s = k.status()
    assert s["days_left"] == 60 and s["refreshed_at"].startswith("2026-12-09") and s["last_error"] is None
    assert not k.due()                              # next one a week later
    clock.skip(days=7, minutes=1)
    assert k.due() and k.refresh() and ig.calls[-1]["access_token"] == "tok-1"


def test_refreshed_token_survives_a_restart(setup):
    db, clock, ig = setup
    k = keeper(db, clock, ig)
    clock.skip(days=8)
    k.refresh()
    assert keeper(db, clock, ig).current() == "tok-1"      # same IG_ACCESS_TOKEN, so the stored one wins


def test_pasting_a_new_token_replaces_the_stored_one(setup):
    db, clock, ig = setup
    k = keeper(db, clock, ig)
    clock.skip(days=8)
    k.refresh()
    k2 = keeper(db, clock, ig, env="brand-new-token")
    assert k2.current() == "brand-new-token" and k2.status()["refreshed_at"] is None and not k2.due()


def test_failure_keeps_the_token_retries_hourly_and_never_logs_it(setup, caplog):
    db, clock, ig = setup
    k = keeper(db, clock, ig)
    clock.skip(days=8)
    ig.fail = "Error validating access token env-token"
    with caplog.at_level(logging.WARNING):
        assert k.refresh() is False
    assert k.current() == "env-token"
    s = k.status()
    assert "<token>" in s["last_error"] and "env-token" not in s["last_error"]
    assert "env-token" not in caplog.text
    assert not k.due()                              # waits an hour before trying again
    clock.skip(minutes=61)
    assert k.due()
    ig.fail = None
    assert k.refresh() and k.status()["last_error"] is None


def test_loud_warning_when_close_to_expiry(setup, caplog):
    db, clock, ig = setup
    k = keeper(db, clock, ig)
    clock.skip(days=55)
    ig.fail = "Session has expired"
    with caplog.at_level(logging.ERROR):
        k.refresh()
    assert "expires in 5 days" in caplog.text and "IG_ACCESS_TOKEN" in caplog.text


def test_worker_tick_checks_at_most_once_a_minute(setup):
    db, clock, ig = setup
    k = keeper(db, clock, ig)
    clock.skip(days=8)
    w = Worker(db, GraphMessenger(k.current, "v21.0", client=ig.client()), token_keeper=k)
    w.tick()
    w.tick()
    assert len(ig.calls) == 1 and k.current() == "tok-1"


def test_admin_shows_status_without_the_token(tmp_path):
    s = Settings(app_secret="x" * 20, verify_token="v" * 20, admin_token="a" * 30, secret_key="s" * 40,
                 database_url=fresh_db(), worker_enabled=False, access_token="secret-live-token",
                 public_base_url="https://stash.example")
    c = TestClient(create_app(s))
    r = c.get("/api/admin/instagram-token", headers={"Authorization": "Bearer " + "a" * 30})
    assert r.status_code == 200 and r.json()["auto_refresh"] is True and r.json()["days_left"] == 60
    assert "secret-live-token" not in r.text
    assert c.get("/api/admin/instagram-token").status_code == 401
