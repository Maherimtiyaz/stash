"""Settings for the waitlist service. All of them start with WAITLIST_, so they never mix
with the core product's variables, even when both run on one machine."""
import os
from dataclasses import dataclass


@dataclass
class Settings:
    database_url: str = "postgresql://localhost/stash_waitlist"   # its own database, never the product's
    public_url: str = "http://localhost:8100"   # where the home page lives, for links and the share image
    ig_username: str = "stash"                    # the handle people DM, shown on the page
    admin_token: str = ""                         # signs in to /waitlist/admin; empty turns it off
    # Inviting: the waitlist asks the core product for a single-use invite through its admin API.
    core_url: str = ""                            # e.g. http://stash:8000 inside Docker; empty = no Invite button
    core_admin_token: str = ""                    # the core's ADMIN_TOKEN
    smtp_host: str = ""                           # empty = emails are logged, not sent
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True
    mail_from: str = ""
    joins_per_minute: int = 6                     # per visitor
    trust_proxy: bool = False                     # read the visitor's IP from X-Forwarded-For (behind Caddy)
    forget_after_days: int = 90                   # delete people's emails this long after they were invited
    alert_webhook_url: str = ""                    # errors go here (ntfy, Discord, Slack or JSON webhook)
    env: str = "development"                      # "production" refuses weak settings

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @classmethod
    def from_env(cls) -> "Settings":
        e = os.environ.get
        return cls(
            database_url=e("WAITLIST_DATABASE_URL", "postgresql://localhost/stash_waitlist"),
            public_url=e("WAITLIST_PUBLIC_URL", "http://localhost:8100").rstrip("/"),
            ig_username=e("WAITLIST_IG_USERNAME", "stash"),
            admin_token=e("WAITLIST_ADMIN_TOKEN", ""),
            core_url=e("WAITLIST_CORE_URL", "").rstrip("/"),
            core_admin_token=e("WAITLIST_CORE_ADMIN_TOKEN", ""),
            smtp_host=e("WAITLIST_SMTP_HOST", ""),
            smtp_port=int(e("WAITLIST_SMTP_PORT", "587")),
            smtp_user=e("WAITLIST_SMTP_USER", ""),
            smtp_password=e("WAITLIST_SMTP_PASSWORD", ""),
            smtp_starttls=e("WAITLIST_SMTP_STARTTLS", "1") == "1",
            mail_from=e("WAITLIST_MAIL_FROM", ""),
            joins_per_minute=int(e("WAITLIST_JOINS_PER_MINUTE", "6")),
            trust_proxy=e("WAITLIST_TRUST_PROXY", "0") == "1",
            forget_after_days=int(e("WAITLIST_FORGET_AFTER_DAYS", "90")),
            alert_webhook_url=e("WAITLIST_ALERT_WEBHOOK_URL", "").strip(),
            env=e("WAITLIST_ENV", "development").strip().lower(),
        )

    def problems(self) -> list[str]:
        """What's unsafe for a live server. Production refuses to start with any of these."""
        p = []
        if self.admin_token and len(self.admin_token) < 24:
            p.append("WAITLIST_ADMIN_TOKEN must be at least 24 random characters (or empty to turn the admin page off)")
        if self.database_url == Settings.database_url:
            p.append("WAITLIST_DATABASE_URL must be set to the waitlist's own database (make_secrets.py prints it)")
        if not self.public_url.startswith("https://"):
            p.append("WAITLIST_PUBLIC_URL must start with https://")
        if self.core_url and not self.core_admin_token:
            p.append("WAITLIST_CORE_ADMIN_TOKEN is needed when WAITLIST_CORE_URL is set")
        return p
