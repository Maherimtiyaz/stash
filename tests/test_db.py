"""The Postgres layer: migrations, rows, and write transactions."""
import threading

import pytest

from app.db import Database, migration_files
from tests.pg import fresh_db


def test_migrations_are_recorded_and_not_rerun():
    db = Database(fresh_db())          # a copy of the migrated template
    with db.connect() as c:
        done = [r["version"] for r in c.execute("SELECT version FROM schema_migrations ORDER BY version")]
    assert done == [v for v, _, _ in migration_files()] and done[0] == 1
    assert db.migrate() == []          # nothing left to apply


def test_rows_read_by_name_position_and_as_dict():
    db = Database(fresh_db())
    with db.tx() as c:
        c.execute("INSERT INTO invites(code, note, created_at) VALUES ('ABC', 'hi', 'now')")
    with db.connect() as c:
        r = c.execute("SELECT code, note FROM invites").fetchone()
    assert r["code"] == r[0] == "ABC" and dict(r) == {"code": "ABC", "note": "hi"} and r.get("nope", 1) == 1


def test_a_failed_transaction_leaves_nothing_behind():
    db = Database(fresh_db())
    with pytest.raises(RuntimeError):
        with db.tx() as c:
            c.execute("INSERT INTO invites(code, created_at) VALUES ('X1', 'now')")
            raise RuntimeError("boom")
    with db.connect() as c:
        assert c.execute("SELECT count(*) FROM invites").fetchone()[0] == 0


def test_write_transactions_run_one_at_a_time():
    """Two check-then-write transactions racing for the last use of an invite: only one may win."""
    db = Database(fresh_db(), max_size=4)
    with db.tx() as c:
        c.execute("INSERT INTO invites(code, max_uses, created_at) VALUES ('LAST', 1, 'now')")
    wins, start = [], threading.Barrier(2)

    def redeem():
        start.wait()
        with db.tx() as c:
            uses, cap = c.execute("SELECT uses, max_uses FROM invites WHERE code = 'LAST'").fetchone()
            if uses < cap:
                threading.Event().wait(0.05)        # widen the window a race would need
                c.execute("UPDATE invites SET uses = uses + 1 WHERE code = 'LAST'")
                wins.append(1)

    ts = [threading.Thread(target=redeem) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(wins) == 1


def test_pile_names_are_unique_ignoring_case():
    import psycopg
    db = Database(fresh_db())
    with db.tx() as c:
        c.execute("INSERT INTO invites(code, created_at) VALUES ('I', 'now')")
        uid = c.execute("INSERT INTO users(name, invite_code, created_at) VALUES ('a', 'I', 'now') RETURNING id").fetchone()[0]
        c.execute("INSERT INTO boards(user_id, name, created_at) VALUES (%s, 'Goa trip', 'now')", (uid,))
    with pytest.raises(psycopg.errors.UniqueViolation):
        with db.tx() as c:
            c.execute("INSERT INTO boards(user_id, name, created_at) VALUES (%s, 'GOA TRIP', 'now')", (uid,))
