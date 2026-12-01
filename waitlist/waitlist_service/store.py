"""The waitlist's own database: one SQLite file, separate from the product's.

Its data has its own lifecycle. People join, get invited, and once they've had their
invite for WAITLIST_FORGET_AFTER_DAYS their row is deleted (forget()), since an
invited person's email is then held by the product, if they signed up at all.
"""
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

SCHEMA_VERSION = 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS signups (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    email        TEXT NOT NULL UNIQUE,
    handle       TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    invited_at   TEXT,
    invite_url   TEXT
);
"""

EMAIL_RE = re.compile(r"^[^@\s<>\"']{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
HANDLE_RE = re.compile(r"^[A-Za-z0-9._]{1,30}$")


class InputError(ValueError):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean_email(raw: str) -> str:
    email = (raw or "").strip().lower()
    if len(email) > 254 or not EMAIL_RE.match(email):
        raise InputError("That email doesn't look right. Check it and try again.")
    return email


def clean_handle(raw: str) -> str:
    handle = (raw or "").strip().removeprefix("@")
    if not handle:
        return ""
    if not HANDLE_RE.match(handle):
        raise InputError("Instagram usernames use only letters, numbers, dots and underscores.")
    return handle.lower()


class Store:
    def __init__(self, path: str):
        self.path = path
        c = sqlite3.connect(path, timeout=10)
        try:
            c.executescript(SCHEMA)  # runs outside tx(): executescript commits on its own
            c.execute("INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
            c.commit()
        finally:
            c.close()

    @contextmanager
    def tx(self):
        c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            raise
        finally:
            c.close()

    def join(self, email: str, handle: str = "") -> dict:
        """Adds someone, or finds them again. Returns their place in line."""
        email, handle = clean_email(email), clean_handle(handle)
        with self.tx() as c:
            row = c.execute("SELECT id, handle FROM signups WHERE email = ?", (email,)).fetchone()
            if row is None:
                sid = c.execute("INSERT INTO signups(email, handle, created_at) VALUES (?,?,?)",
                                (email, handle, now())).lastrowid
            else:
                sid = row["id"]
                if handle and not row["handle"]:
                    c.execute("UPDATE signups SET handle = ? WHERE id = ?", (handle, sid))
            position = c.execute("SELECT COUNT(*) FROM signups WHERE id <= ?", (sid,)).fetchone()[0]
        return {"email": email, "position": position, "already": row is not None}

    def get(self, signup_id: int) -> dict | None:
        with self.tx() as c:
            row = c.execute("SELECT * FROM signups WHERE id = ?", (signup_id,)).fetchone()
        return dict(row) if row else None

    def list(self) -> list[dict]:
        with self.tx() as c:
            rows = c.execute("SELECT * FROM signups ORDER BY id").fetchall()
        return [dict(r, position=i + 1) for i, r in enumerate(rows)]

    def mark_invited(self, signup_id: int, url: str) -> None:
        with self.tx() as c:
            c.execute("UPDATE signups SET invited_at = ?, invite_url = ? WHERE id = ?", (now(), url, signup_id))

    def forget(self, days: int) -> int:
        """Deletes people invited more than `days` ago. Returns how many."""
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        with self.tx() as c:
            return c.execute("DELETE FROM signups WHERE invited_at IS NOT NULL AND invited_at < ?", (cutoff,)).rowcount
