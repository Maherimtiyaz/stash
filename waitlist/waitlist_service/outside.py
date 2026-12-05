"""The waitlist's two connections to the outside: email, and the core product's invite API."""
import logging
import smtplib
from email.message import EmailMessage

import httpx

log = logging.getLogger("waitlist")


class DryRunMailer:
    configured = False

    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, text: str) -> None:
        log.info("DRY-RUN email to %s: %s", to, subject)
        self.sent.append((to, subject, text))


class SmtpMailer:
    configured = True

    def __init__(self, host: str, port: int, user: str, password: str, sender: str, starttls: bool = True):
        self.host, self.port, self.user, self.password, self.sender, self.starttls = host, port, user, password, sender, starttls

    def send(self, to: str, subject: str, text: str) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.sender, to, subject
        msg.set_content(text)
        with smtplib.SMTP(self.host, self.port, timeout=15) as s:
            if self.starttls:
                s.starttls()
            if self.user:
                s.login(self.user, self.password)
            s.send_message(msg)


class CoreInvites:
    """Asks the core product for a single-use invite, over its admin API (POST /api/admin/invites).
    This HTTP call is the only thing the waitlist knows about the product."""

    def __init__(self, base_url: str, admin_token: str, client: httpx.Client | None = None):
        self.base_url, self.token = base_url, admin_token
        self.client = client or httpx.Client(timeout=10)

    def create(self, note: str) -> str:
        r = self.client.post(f"{self.base_url}/api/admin/invites", json={"note": note[:80], "max_uses": 1, "expires_in_days": 14},
                             headers={"Authorization": f"Bearer {self.token}"})
        if r.status_code >= 400:
            raise RuntimeError(f"the product refused to make an invite (HTTP {r.status_code})")
        return r.json()["url"]


# ---------------------------------------------------------------- alerts
import re as _re
import time as _time
from urllib.parse import urlparse as _urlparse

_EMAIL = _re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


class WebhookAlerts(logging.Handler):
    """Sends ERROR log lines to WAITLIST_ALERT_WEBHOOK_URL (ntfy, Discord, Slack or JSON), at most once
    per `every` seconds for the same message, with emails removed. The waitlist's own copy: it shares
    no code with the product."""

    def __init__(self, url: str, every: int = 1800, client: httpx.Client | None = None):
        super().__init__(level=logging.ERROR)
        self.url, self.every = url, every
        self.client = client or httpx.Client(timeout=10)
        self.last: dict[str, float] = {}
        self.sent: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        if not self.url or record.name.startswith(("httpx", "httpcore")):
            return
        key, t = f"{record.name}:{record.msg}", _time.monotonic()
        if key in self.last and t - self.last[key] < self.every:
            return
        self.last[key] = t
        text = _EMAIL.sub("<email>", record.getMessage().splitlines()[0])[:300]
        if record.exc_info and record.exc_info[0]:
            text += f" ({record.exc_info[0].__name__})"
        self.send(text)

    def send(self, text: str) -> None:
        self.sent.append(text)
        title = "Stash waitlist: " + text
        host = _urlparse(self.url).hostname or ""
        try:
            if host.endswith("discord.com"):
                self.client.post(self.url, json={"content": f"**{title}**"[:1900]})
            elif host == "hooks.slack.com":
                self.client.post(self.url, json={"text": f"*{title}*"})
            elif host.startswith("ntfy."):
                self.client.post(self.url, content=text.encode(), headers={"Title": "Stash waitlist", "Priority": "high"})
            else:
                self.client.post(self.url, json={"title": "Stash waitlist", "text": text})
        except Exception:  # noqa: BLE001 - an alert must never take the service down
            pass
