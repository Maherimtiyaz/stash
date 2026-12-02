"""Postgres for tests: every test gets its own fresh, migrated database.

Point STASH_TEST_DATABASE_URL at a server where the user may create databases
(default: postgresql://postgres@127.0.0.1:5432/postgres). A template database is
migrated once per run, and each test's database is a copy of it, so tests are fast
and never see each other's data.
"""
import os
import uuid

import psycopg
from psycopg.conninfo import make_conninfo

ADMIN_URL = os.environ.get("STASH_TEST_DATABASE_URL", "postgresql://postgres@127.0.0.1:5432/postgres")
TEMPLATE = f"stash_test_tpl_{os.getpid()}"
made: list[str] = []


def admin():
    return psycopg.connect(ADMIN_URL, autocommit=True)


def url(name: str) -> str:
    return make_conninfo(ADMIN_URL, dbname=name)


def fresh_db() -> str:
    """A new empty-but-migrated database for one test; dropped when the test ends."""
    name = f"stash_test_{uuid.uuid4().hex[:12]}"
    with admin() as c:
        c.execute(f'CREATE DATABASE "{name}" TEMPLATE "{TEMPLATE}"')
    made.append(name)
    return url(name)


def drop(names: list[str]) -> None:
    with admin() as c:
        for n in names:
            c.execute(f'DROP DATABASE IF EXISTS "{n}" WITH (FORCE)')
