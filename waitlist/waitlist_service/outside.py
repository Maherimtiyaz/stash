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
