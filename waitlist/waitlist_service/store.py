"""The waitlist's own database: a PostgreSQL database of its own, separate from the product's.

Its data has its own lifecycle. People join, get invited, and once they've had their
invite for WAITLIST_FORGET_AFTER_DAYS their row is deleted (forget()), since an
invited person's email is then held by the product, if they signed up at all.
"""
import re
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

MIGRATIONS = Path(__file__).parent / "migrations"
WRITE_LOCK = 0x5741_17   # advisory lock ids, separate from the product's
MIGRATE_LOCK = 0x5741_18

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
    _open: list = []   # so tests can close every pool they made

    def __init__(self, url: str, max_size: int = 5, wait: float = 30.0):
        self.pool = ConnectionPool(url, min_size=1, max_size=max_size, open=False, name="waitlist",
                                   kwargs={"autocommit": True, "row_factory": dict_row})
        self.pool.open(wait=True, timeout=wait)
        Store._open.append(self)
        self.migrate()

    def close(self) -> None:
        self.pool.close()

    @contextmanager
    def tx(self):
        """A write transaction: all or nothing, one at a time."""
        with self.pool.connection() as c, c.transaction():
            c.execute("SELECT pg_advisory_xact_lock(%s)", (WRITE_LOCK,))
            yield c

    def migrate(self) -> list[int]:
        """Applies migrations/NNN_*.sql not yet recorded. Safe when several processes start at once."""
        applied = []
        with self.pool.connection() as c, c.transaction():
            c.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATE_LOCK,))
            c.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)")
            done = {r["version"] for r in c.execute("SELECT version FROM schema_migrations")}
            for f in sorted(MIGRATIONS.glob("*.sql")):
                m = re.match(r"(\d+)_(.+)\.sql$", f.name)
                if m and int(m[1]) not in done:
                    c.execute(f.read_text())
                    c.execute("INSERT INTO schema_migrations VALUES (%s,%s,%s)", (int(m[1]), m[2], now()))
                    applied.append(int(m[1]))
        return applied

    def join(self, email: str, handle: str = "") -> dict:
        """Adds someone, or finds them again. Returns their place in line."""
        email, handle = clean_email(email), clean_handle(handle)
        with self.tx() as c:
            row = c.execute("SELECT id, handle FROM signups WHERE email = %s", (email,)).fetchone()
            if row is None:
                sid = c.execute("INSERT INTO signups(email, handle, created_at) VALUES (%s,%s,%s) RETURNING id",
                                (email, handle, now())).fetchone()["id"]
            else:
                sid = row["id"]
                if handle and not row["handle"]:
                    c.execute("UPDATE signups SET handle = %s WHERE id = %s", (handle, sid))
            position = c.execute("SELECT COUNT(*) AS n FROM signups WHERE id <= %s", (sid,)).fetchone()["n"]
        return {"email": email, "position": position, "already": row is not None}

    def get(self, signup_id: int) -> dict | None:
        with self.pool.connection() as c:
            return c.execute("SELECT * FROM signups WHERE id = %s", (signup_id,)).fetchone()

    def list(self) -> list[dict]:
        with self.pool.connection() as c:
            rows = c.execute("SELECT * FROM signups ORDER BY id").fetchall()
        return [dict(r, position=i + 1) for i, r in enumerate(rows)]

    def mark_invited(self, signup_id: int, url: str) -> None:
        with self.tx() as c:
            c.execute("UPDATE signups SET invited_at = %s, invite_url = %s WHERE id = %s", (now(), url, signup_id))

    def forget(self, days: int) -> int:
        """Deletes people invited more than `days` ago. Returns how many."""
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        with self.tx() as c:
            return c.execute("DELETE FROM signups WHERE invited_at IS NOT NULL AND invited_at < %s", (cutoff,)).rowcount
