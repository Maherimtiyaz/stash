"""Keeps the Instagram access token alive.

A long-lived Instagram token lasts 60 days. Once it is at least 24 hours old,
Instagram swaps it for a fresh 60-day token:

    GET https://graph.instagram.com/refresh_access_token
        ?grant_type=ig_refresh_token&access_token=<current token>

Stash does that once a week from the worker, so the token never gets close to expiring.
The token in use is kept in the database (table app_tokens), because the one in
IG_ACCESS_TOKEN goes stale after the first refresh. Pasting a new IG_ACCESS_TOKEN
(e.g. after it was revoked) is noticed on start-up and replaces the stored one.
"""
import hashlib
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Callable

import httpx

from .db import Database

log = logging.getLogger("stash.tokens")

REFRESH_URL = "https://graph.instagram.com/refresh_access_token"
NAME = "instagram"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(d: datetime) -> str:
    return d.isoformat(timespec="seconds")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class TokenKeeper:
    REFRESH_AFTER = timedelta(days=7)    # refresh weekly: about 53 days of margin, always
    MIN_AGE = timedelta(hours=24)        # Instagram refuses to refresh a younger token
    LIFETIME = timedelta(days=60)        # assumed for a pasted token until Instagram tells us
    RETRY_AFTER = timedelta(hours=1)     # after a failed refresh
    WARN_WITHIN = timedelta(days=10)     # log loudly when this close to expiry

    def __init__(self, db: Database, env_token: str, client: httpx.Client | None = None,
                 clock: Callable[[], datetime] = _utcnow):
        self.db = db
        self.client = client or httpx.Client(timeout=15)
        self.clock = clock
        self._next_check = 0.0           # monotonic; keeps the every-second worker tick cheap
        self._token = self._seed(env_token)

    def _seed(self, env_token: str) -> str:
        h = _hash(env_token)
        with self.db.tx() as c:
            row = c.execute("SELECT token, seed_hash FROM app_tokens WHERE name = %s", (NAME,)).fetchone()
            if row and row["seed_hash"] == h:
                return row["token"]
            t = self.clock()
            c.execute(
                "INSERT INTO app_tokens(name, token, seed_hash, obtained_at, expires_at) VALUES (%s,%s,%s,%s,%s) "
                "ON CONFLICT(name) DO UPDATE SET token = excluded.token, seed_hash = excluded.seed_hash, "
                "obtained_at = excluded.obtained_at, expires_at = excluded.expires_at, "
                "refreshed_at = NULL, checked_at = NULL, last_error = NULL",
                (NAME, env_token, h, _iso(t), _iso(t + self.LIFETIME)),
            )
        if row:
            log.info("IG_ACCESS_TOKEN changed: using the new token")
        return env_token

    def current(self) -> str:
        return self._token

    def _row(self):
        with self.db.connect() as c:
            return c.execute("SELECT * FROM app_tokens WHERE name = %s", (NAME,)).fetchone()

    def due(self) -> bool:
        r, t = self._row(), self.clock()
        last = datetime.fromisoformat(r["refreshed_at"] or r["obtained_at"])
        if t - datetime.fromisoformat(r["obtained_at"]) < self.MIN_AGE or t - last < self.REFRESH_AFTER:
            return False
        return not (r["checked_at"] and t - datetime.fromisoformat(r["checked_at"]) < self.RETRY_AFTER)

    def maybe_refresh(self) -> bool:
        """Called every worker tick. Does real work at most once a minute, and calls Instagram
        only when a refresh is due. Returns True when the token was refreshed."""
        if time.monotonic() < self._next_check:
            return False
        self._next_check = time.monotonic() + 60
        if not self.due():
            return False
        return self.refresh()

    def refresh(self) -> bool:
        t, old = self.clock(), self._token
        try:
            r = self.client.get(REFRESH_URL, params={"grant_type": "ig_refresh_token", "access_token": old})
            body = r.json() if r.headers.get("content-type", "").startswith(("application/json", "text/javascript")) else {}
            if r.status_code >= 400 or not body.get("access_token"):
                err = (body.get("error") or {}).get("message") or f"HTTP {r.status_code}"
                raise RuntimeError(err)
        except Exception as e:
            msg = str(e).replace(old, "<token>")[:300]
            with self.db.tx() as c:
                c.execute("UPDATE app_tokens SET checked_at = %s, last_error = %s WHERE name = %s", (_iso(t), msg, NAME))
            self._warn_if_close()
            log.warning("Instagram token refresh failed (will retry in an hour): %s", msg)
            return False
        new = body["access_token"]
        expires = t + timedelta(seconds=int(body.get("expires_in") or self.LIFETIME.total_seconds()))
        with self.db.tx() as c:
            c.execute(
                "UPDATE app_tokens SET token = %s, refreshed_at = %s, checked_at = %s, expires_at = %s, last_error = NULL "
                "WHERE name = %s", (new, _iso(t), _iso(t), _iso(expires), NAME))
        self._token = new
        log.info("Instagram token refreshed; valid until %s", _iso(expires)[:10])
        return True

    def _warn_if_close(self) -> None:
        left = datetime.fromisoformat(self._row()["expires_at"]) - self.clock()
        if left < self.WARN_WITHIN:
            log.error("Instagram token expires in %s days and could not be refreshed. Generate a new one in the "
                      "Meta app (API setup with Instagram login) and put it in IG_ACCESS_TOKEN.", max(0, left.days))

    def status(self) -> dict:
        """For the admin page. Never includes the token itself."""
        r = self._row()
        left = datetime.fromisoformat(r["expires_at"]) - self.clock()
        return {"expires_at": r["expires_at"], "days_left": max(0, round(left.total_seconds() / 86400)), "refreshed_at": r["refreshed_at"],
                "last_error": r["last_error"], "auto_refresh": True}
