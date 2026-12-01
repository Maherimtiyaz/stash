import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS invites (
    code        TEXT PRIMARY KEY,
    note        TEXT NOT NULL DEFAULT '',
    max_uses    INTEGER NOT NULL DEFAULT 1,
    uses        INTEGER NOT NULL DEFAULT 0,
    expires_at  TEXT,
    revoked     INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL DEFAULT '',
    invite_code TEXT NOT NULL REFERENCES invites(code),
    status      TEXT NOT NULL DEFAULT 'active',   -- active | revoked
    created_at  TEXT NOT NULL
);
-- One-time code the user DMs to @stash to prove which Instagram account is theirs.
CREATE TABLE IF NOT EXISTS link_codes (
    code        TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    expires_at  TEXT NOT NULL,
    used_at     TEXT
);
-- Instagram-scoped sender ID (IGSID) -> Stash user.
CREATE TABLE IF NOT EXISTS ig_accounts (
    igsid       TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL UNIQUE REFERENCES users(id),
    linked_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS saves (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id),
    mid          TEXT NOT NULL,
    kind         TEXT NOT NULL,               -- reel | post | link
    item_key     TEXT NOT NULL,               -- reel id or normalised URL, for dedupe
    url          TEXT NOT NULL DEFAULT '',
    caption      TEXT NOT NULL DEFAULT '',
    category     TEXT,
    tags         TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL DEFAULT 'queued',  -- queued | done | failed
    created_at   TEXT NOT NULL,
    processed_at TEXT,
    UNIQUE (user_id, item_key)
);
-- Every inbound message ID we've handled. Meta retries webhooks, so this makes handling idempotent.
CREATE TABLE IF NOT EXISTS seen_messages (
    mid         TEXT PRIMARY KEY,
    seen_at     TEXT NOT NULL
);
-- Replies are queued here and sent by the worker, so the webhook returns fast and sends can retry.
CREATE TABLE IF NOT EXISTS outbox (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    igsid       TEXT NOT NULL,
    text        TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'pending',  -- pending | sent | failed
    attempts    INTEGER NOT NULL DEFAULT 0,
    last_error  TEXT,
    created_at  TEXT NOT NULL
);
-- Single-use sign-in links for the web app (only a hash of the token is stored).
CREATE TABLE IF NOT EXISTS login_links (
    token_hash  TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    used_at     TEXT
);
-- Web app sessions. Signing out sets revoked_at.
CREATE TABLE IF NOT EXISTS sessions (
    token_hash   TEXT PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES users(id),
    created_at   TEXT NOT NULL,
    expires_at   TEXT NOT NULL,
    last_seen_at TEXT,
    revoked_at   TEXT
);
-- Browser/phone push subscriptions (Web Push). One member can have several devices.
CREATE TABLE IF NOT EXISTS push_subscriptions (
    endpoint    TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    p256dh      TEXT NOT NULL,
    auth        TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    last_error  TEXT
);
-- Each upload of an Instagram export, so it can be listed and undone.
CREATE TABLE IF NOT EXISTS imports (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(id),
    file_name      TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL,
    found          INTEGER NOT NULL DEFAULT 0,
    added          INTEGER NOT NULL DEFAULT 0,
    duplicates     INTEGER NOT NULL DEFAULT 0,
    boards_created TEXT NOT NULL DEFAULT '[]',   -- JSON list of board ids made by this import
    undone_at      TEXT
);
-- User-made boards (collections). A save sits on at most one board.
CREATE TABLE IF NOT EXISTS boards (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    name        TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    UNIQUE (user_id, name)
);
CREATE TABLE IF NOT EXISTS waitlist (
    igsid       TEXT PRIMARY KEY,
    created_at  TEXT NOT NULL,
    invited     INTEGER NOT NULL DEFAULT 0
);
-- People who left their email on the public home page (app/waitlist.py).
CREATE TABLE IF NOT EXISTS signups (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    email        TEXT NOT NULL UNIQUE,
    handle       TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    invited_at   TEXT,
    invite_code  TEXT
);
-- The Instagram access token currently in use. It starts as IG_ACCESS_TOKEN and is
-- refreshed automatically (app/tokens.py); seed_hash notices when a new one is pasted in.
CREATE TABLE IF NOT EXISTS app_tokens (
    name          TEXT PRIMARY KEY,
    token         TEXT NOT NULL,
    seed_hash     TEXT NOT NULL,
    obtained_at   TEXT NOT NULL,
    expires_at    TEXT NOT NULL,
    refreshed_at  TEXT,
    checked_at    TEXT,
    last_error    TEXT
);
"""


# Columns added after the first release. Applied to existing databases on start-up.
SAVE_COLUMNS = {
    "creator": "TEXT NOT NULL DEFAULT ''",
    "progress": "TEXT NOT NULL DEFAULT 'try'",     # try | done | skip (the person's own status)
    "note": "TEXT NOT NULL DEFAULT ''",
    "board_id": "INTEGER REFERENCES boards(id) ON DELETE SET NULL",
    "plan_day": "TEXT",                            # ISO date the person planned it for
    "remind_at": "TEXT",                           # ISO datetime (UTC)
    "reviewed_at": "TEXT",                         # last time it was shown in Rediscover
    "reminded_at": "TEXT",                         # when the reminder went out (NULL = still due)
    "remind_channel": "TEXT",                      # dm | push | email | failed
    "import_id": "INTEGER",                        # set when the save came from an Instagram export
}
# Columns added to other tables after the first release.
EXTRA_COLUMNS = {
    "ig_accounts": {"last_message_at": "TEXT"},     # Instagram allows bot DMs for 24 h after this
    "users": {"timezone": "TEXT NOT NULL DEFAULT ''"},  # IANA name from the web app, e.g. Asia/Kolkata
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str):
        self.path = path
        with self.connect() as c:
            c.executescript(SCHEMA)
            for table, cols in {"saves": SAVE_COLUMNS, **EXTRA_COLUMNS}.items():
                have = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
                for col, ddl in cols.items():
                    if col not in have:
                        c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
            c.execute("UPDATE saves SET category = 'Tech' WHERE category = 'Coding'")  # renamed shelf

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def tx(self):
        """A write transaction. BEGIN IMMEDIATE takes the write lock up front."""
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                yield c
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
