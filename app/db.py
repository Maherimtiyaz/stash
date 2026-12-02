"""PostgreSQL access for the product.

- A small connection pool (psycopg 3) shared by web requests and the worker thread.
- Rows behave like the old sqlite3.Row: by name (row["email"]), by position (row[0]),
  and dict(row).
- The schema lives in app/migrations/NNN_name.sql, applied in order on start-up and
  recorded in schema_migrations. Add a new numbered file to change it; never edit an
  applied one.
- Write transactions (tx()) run one at a time across all processes, via a Postgres
  advisory lock. That keeps the check-then-write steps in the code (redeeming an
  invite, using a sign-in link once) exactly as safe as they were, and is far below
  the write rate a private beta needs. Reads (connect()) run in parallel.
"""
import logging
import re
import weakref
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from psycopg_pool import ConnectionPool

log = logging.getLogger("stash.db")

MIGRATIONS = Path(__file__).parent / "migrations"
WRITE_LOCK = 0x57A54  # advisory lock id for write transactions ("STASH")
MIGRATE_LOCK = 0x57A55


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Row(tuple):
    """A result row readable by column name or position, like sqlite3.Row."""
    __slots__ = ()
    _index: dict

    def __getitem__(self, key):
        if isinstance(key, str):
            return tuple.__getitem__(self, self._index[key])
        return tuple.__getitem__(self, key)

    def keys(self):
        return list(self._index)

    def get(self, key, default=None):
        return self[key] if key in self._index else default


def row_factory(cursor):
    names = [d.name for d in cursor.description or []]
    cls = type("Row", (Row,), {"_index": {n: i for i, n in enumerate(names)}, "__slots__": ()})
    return lambda values: cls(values)


def migration_files() -> list[tuple[int, str, Path]]:
    out = []
    for f in sorted(MIGRATIONS.glob("*.sql")):
        m = re.match(r"(\d+)_(.+)\.sql$", f.name)
        if m:
            out.append((int(m[1]), m[2], f))
    return out


class Database:
    _open: "weakref.WeakSet[Database]" = weakref.WeakSet()   # so tests can close every pool they made

    def __init__(self, url: str, min_size: int = 1, max_size: int = 10, wait: float = 30.0):
        self.url = url
        self.pool = ConnectionPool(url, min_size=min_size, max_size=max_size, open=False, name="stash",
                                   kwargs={"autocommit": True, "row_factory": row_factory})
        self.pool.open(wait=True, timeout=wait)   # waits for Postgres to come up, e.g. right after a deploy
        Database._open.add(self)
        self.migrate()

    def close(self) -> None:
        self.pool.close()

    @contextmanager
    def connect(self):
        """A connection for reads (autocommit). Each statement sees committed data."""
        with self.pool.connection() as c:
            yield c

    @contextmanager
    def tx(self):
        """A write transaction: all or nothing, one at a time."""
        with self.pool.connection() as c:
            with c.transaction():
                c.execute("SELECT pg_advisory_xact_lock(%s)", (WRITE_LOCK,))
                yield c

    def migrate(self) -> list[int]:
        """Applies migrations not yet recorded. Safe when several processes start at once."""
        applied = []
        with self.pool.connection() as c, c.transaction():
            c.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATE_LOCK,))
            c.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)")
            done = {r[0] for r in c.execute("SELECT version FROM schema_migrations")}
            for version, name, f in migration_files():
                if version in done:
                    continue
                c.execute(f.read_text())
                c.execute("INSERT INTO schema_migrations(version, name, applied_at) VALUES (%s,%s,%s)", (version, name, now()))
                applied.append(version)
        if applied:
            log.info("database migrated: applied %s", applied)
        return applied

