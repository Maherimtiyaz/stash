"""The public waitlist: people leave an email on the home page; an admin invites them in batches.

Separate from the Instagram waitlist (people who DM @stash and reply WAITLIST, table
`waitlist`), because these people haven't messaged the account yet, so Instagram's
24-hour rule means only email can reach them.
"""
import logging
import re

from .access import Access
from .db import Database, now

log = logging.getLogger("stash.waitlist")

EMAIL_RE = re.compile(r"^[^@\s<>\"']{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
HANDLE_RE = re.compile(r"^[A-Za-z0-9._]{1,30}$")


class WaitlistError(ValueError):
    pass


def clean_email(raw: str) -> str:
    email = (raw or "").strip().lower()
    if len(email) > 254 or not EMAIL_RE.match(email):
        raise WaitlistError("That email doesn't look right. Check it and try again.")
    return email


def clean_handle(raw: str) -> str:
    handle = (raw or "").strip().removeprefix("@")
    if not handle:
        return ""
    if not HANDLE_RE.match(handle):
        raise WaitlistError("Instagram usernames use only letters, numbers, dots and underscores.")
    return handle.lower()


class Waitlist:
    def __init__(self, db: Database, access: Access, mailer, public_base_url: str):
        self.db, self.access, self.mailer, self.base = db, access, mailer, public_base_url

    def join(self, email: str, handle: str = "") -> dict:
        """Adds someone (or finds them again). Returns their place in line."""
        email, handle = clean_email(email), clean_handle(handle)
        with self.db.tx() as c:
            row = c.execute("SELECT id, handle FROM signups WHERE email = ?", (email,)).fetchone()
            already = row is not None
            if row is None:
                sid = c.execute("INSERT INTO signups(email, handle, created_at) VALUES (?,?,?)",
                                (email, handle, now())).lastrowid
            else:
                sid = row["id"]
                if handle and not row["handle"]:
                    c.execute("UPDATE signups SET handle = ? WHERE id = ?", (handle, sid))
            position = c.execute("SELECT COUNT(*) FROM signups WHERE id <= ?", (sid,)).fetchone()[0]
        return {"email": email, "position": position, "already": already}

    def confirm(self, email: str, position: int) -> None:
        """One email to say they're on the list. Runs after the response is sent."""
        try:
            self.mailer.send(email, "You're on the Stash waitlist",
                             f"You're #{position} in line for Stash.\n\n"
                             "Stash keeps the reels you save on Instagram sorted, searchable and ready when you "
                             "planned them. We let people in in small batches, and we'll email you once, at this "
                             "address, when your invite is ready.\n\n"
                             f"{self.base}/\n")
        except Exception:
            log.exception("waitlist confirmation to a new signup failed")

    def list(self) -> list[dict]:
        with self.db.connect() as c:
            return [dict(r, position=i + 1) for i, r in enumerate(
                c.execute("SELECT id, email, handle, created_at, invited_at, invite_code FROM signups ORDER BY id"))]

    def invite(self, signup_id: int) -> dict:
        """Makes a single-use invite for this person and emails it. Returns the link either way,
        so an admin without email set up can send it by hand."""
        with self.db.connect() as c:
            row = c.execute("SELECT * FROM signups WHERE id = ?", (signup_id,)).fetchone()
        if not row:
            raise KeyError(signup_id)
        inv = self.access.create_invite(f"waitlist: {row['email']}", 1, 14)
        url = f"{self.base}/i/{inv['code']}"
        with self.db.tx() as c:
            c.execute("UPDATE signups SET invited_at = ?, invite_code = ? WHERE id = ?", (now(), inv["code"], signup_id))
        emailed = True
        try:
            self.mailer.send(row["email"], "Your Stash invite is ready ✦",
                             "Your spot on Stash is ready.\n\n"
                             f"Open this link to join (it works once, within 14 days):\n{url}\n\n"
                             "It takes a minute: you'll send a short code to @stash on Instagram, and from then on "
                             "any reel you share with @stash is saved, sorted and searchable.\n")
        except Exception:
            log.exception("invite email failed")
            emailed = False
        return {"url": url, "code": inv["code"], "emailed": emailed and getattr(self.mailer, "configured", False)}
