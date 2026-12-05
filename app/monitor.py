"""Knowing when Stash is unwell, before members do.

- health(): the checks behind /healthz. An outside uptime service polls it and pages you
  when it fails or the server stops answering.
- Alerter: sends a short message to your phone or chat (ALERT_WEBHOOK_URL: ntfy, Discord,
  Slack or any JSON webhook) and/or by email (ALERT_EMAIL). The same problem alerts at most
  once per ALERT_EVERY_MINUTES, with a count of repeats, so a bad hour is one message.
- AlertHandler: every ERROR in the logs becomes an alert, with personal details removed
  (emails, Instagram IDs, tokens). The last 50 also show on the admin page.
- watch(): the worker runs the health checks every few minutes and alerts on anything
  that isn't ok (stuck messages, late reminders, an expiring Instagram token).
"""
import logging
import queue
import re
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import httpx

log = logging.getLogger("stash.monitor")

STUCK_AFTER = timedelta(minutes=15)       # a reply or reminder this late means something is wrong
WORKER_STALL = 120                        # seconds without a worker tick
TOKEN_WARN_DAYS = 10

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_LONG_ID = re.compile(r"\b\d{8,}\b")
_SECRET = re.compile(r"\b(?:[ls]_[\w-]{10,}|[A-Za-z0-9_-]{32,})\b")


def redact(text: str) -> str:
    """Strips what could identify a member from an alert: emails, Instagram IDs, tokens."""
    text = _EMAIL.sub("<email>", text or "")
    text = _SECRET.sub("<secret>", text)
    return _LONG_ID.sub("<id>", text)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Alerter:
    def __init__(self, webhook_url: str = "", mailer=None, email: str = "", every_minutes: int = 30,
                 client: httpx.Client | None = None, background: bool = True, name: str = "Stash"):
        self.url, self.mailer, self.email, self.name = webhook_url, mailer, email, name
        self.gap = every_minutes * 60
        self.client = client or httpx.Client(timeout=10)
        self.last: dict[str, float] = {}
        self.repeats: dict[str, int] = {}
        self.recent: deque = deque(maxlen=50)      # for the admin page
        self.sent: list[tuple[str, str]] = []      # what went out (handy in tests and dry runs)
        self._q: queue.Queue | None = None
        if background and self.configured:
            self._q = queue.Queue(maxsize=200)
            threading.Thread(target=self._drain, name="stash-alerts", daemon=True).start()

    @property
    def configured(self) -> bool:
        return bool(self.url or (self.email and self.mailer and getattr(self.mailer, "configured", False)))

    def alert(self, key: str, title: str, detail: str = "") -> bool:
        """Queues an alert unless the same key alerted recently. Returns True if it will be sent."""
        title, detail = redact(title)[:150], redact(detail)[:800]
        self.recent.appendleft({"at": _now().isoformat(timespec="seconds"), "title": title, "detail": detail})
        t = time.monotonic()
        if key in self.last and t - self.last[key] < self.gap:
            self.repeats[key] = self.repeats.get(key, 0) + 1
            return False
        self.last[key] = t
        n = self.repeats.pop(key, 0)
        if n:
            detail = f"{detail}\n(and {n} more like this since the last alert)".strip()
        if not self.configured:
            log.info("alert (no channel set up): %s", title)
            return False
        if self._q is not None:
            try:
                self._q.put_nowait((title, detail))
            except queue.Full:
                return False
        else:
            self._send(title, detail)
        return True

    def _drain(self) -> None:
        while True:
            title, detail = self._q.get()
            self._send(title, detail)

    def _send(self, title: str, detail: str) -> None:
        self.sent.append((title, detail))
        subject = f"{self.name}: {title}"
        if self.url:
            try:
                host = urlparse(self.url).hostname or ""
                if host.endswith("discord.com") or host.endswith("discordapp.com"):
                    r = self.client.post(self.url, json={"content": f"**{subject}**\n{detail}"[:1900]})
                elif host == "hooks.slack.com":
                    r = self.client.post(self.url, json={"text": f"*{subject}*\n{detail}"})
                elif host.startswith("ntfy.") or "/ntfy" in self.url:
                    r = self.client.post(self.url, content=(detail or title).encode(),
                                         headers={"Title": subject.encode("ascii", "replace").decode(), "Priority": "high", "Tags": "warning"})
                else:
                    r = self.client.post(self.url, json={"title": subject, "text": detail})
                if r.status_code >= 400:
                    log.warning("alert webhook answered %s", r.status_code)
            except Exception as e:  # noqa: BLE001 - an alert must never take the app down
                log.warning("alert webhook failed: %s", type(e).__name__)
        if self.email and self.mailer and getattr(self.mailer, "configured", False):
            try:
                self.mailer.send(self.email, subject, detail or title)
            except Exception as e:  # noqa: BLE001
                log.warning("alert email failed: %s", type(e).__name__)


class AlertHandler(logging.Handler):
    """Turns ERROR log lines into alerts. Grouped by where they come from and what they say."""

    def __init__(self, alerter: Alerter):
        super().__init__(level=logging.ERROR)
        self.alerter = alerter

    def emit(self, record: logging.LogRecord) -> None:
        if record.name.startswith(("stash.monitor", "httpx", "httpcore")):
            return                                       # never alert about alerting
        try:
            what = record.getMessage().splitlines()[0]
            if record.exc_info and record.exc_info[0]:
                what += f" ({record.exc_info[0].__name__})"
            self.alerter.alert(f"log:{record.name}:{record.msg}", what, f"{record.levelname} in {record.name}")
        except Exception:  # noqa: BLE001
            pass


def health(db, worker=None, token_keeper=None, worker_enabled: bool = True) -> dict:
    """What /healthz reports. ok is False when anything a member would notice is wrong."""
    checks: dict[str, str] = {}
    try:
        cutoff = (_now() - STUCK_AFTER).isoformat(timespec="seconds")
        with db.connect() as c:
            checks["database"] = "ok"
            stuck = c.execute("SELECT 1 FROM outbox WHERE status = 'pending' AND created_at < %s LIMIT 1", (cutoff,)).fetchone()
            checks["messages"] = "stuck" if stuck else "ok"
            late = c.execute("SELECT 1 FROM saves s JOIN users u ON u.id = s.user_id WHERE s.remind_at < %s "
                             "AND s.reminded_at IS NULL AND u.status = 'active' LIMIT 1", (cutoff,)).fetchone()
            checks["reminders"] = "late" if late else "ok"
    except Exception:  # noqa: BLE001
        checks["database"] = "down"
    if not worker_enabled:
        checks["worker"] = "off"
    elif worker is not None:
        checks["worker"] = "ok" if time.monotonic() - worker.last_tick < WORKER_STALL else "stalled"
    if token_keeper is not None:
        try:
            checks["instagram_token"] = "ok" if token_keeper.status()["days_left"] >= TOKEN_WARN_DAYS else "expiring"
        except Exception:  # noqa: BLE001
            checks["instagram_token"] = "unknown"
    bad = {k: v for k, v in checks.items() if v not in ("ok", "off")}
    return {"ok": not bad, "checks": checks}


SAY = {
    "database": "The database can't be reached",
    "messages": "Replies to Instagram are stuck (pending for over 15 minutes)",
    "reminders": "Reminders are running late (over 15 minutes past due)",
    "worker": "The background worker has stalled",
    "instagram_token": f"The Instagram token expires in under {TOKEN_WARN_DAYS} days and isn't renewing",
}


def watch(alerter: Alerter, report: dict) -> list[str]:
    """Alerts for every check that isn't ok. Returns the keys it alerted on."""
    out = []
    for name, state in report["checks"].items():
        if state not in ("ok", "off") and alerter.alert(f"health:{name}", SAY.get(name, f"{name}: {state}"),
                                                        f"Health check '{name}' is {state}. See /healthz."):
            out.append(name)
    return out
