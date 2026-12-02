"""Postgres for the waitlist's tests: each test gets its own fresh, migrated database.

WAITLIST_TEST_DATABASE_URL points at a server where the user may create databases
(default: postgresql://postgres@127.0.0.1:5432/postgres).
"""
import os
import uuid

import psycopg
from psycopg.conninfo import make_conninfo

ADMIN_URL = os.environ.get("WAITLIST_TEST_DATABASE_URL", "postgresql://postgres@127.0.0.1:5432/postgres")
TEMPLATE = f"waitlist_test_tpl_{os.getpid()}"
made: list[str] = []


def admin():
    return psycopg.connect(ADMIN_URL, autocommit=True)


def url(name: str) -> str:
    return make_conninfo(ADMIN_URL, dbname=name)


def fresh_db() -> str:
    name = f"waitlist_test_{uuid.uuid4().hex[:12]}"
    with admin() as c:
        c.execute(f'CREATE DATABASE "{name}" TEMPLATE "{TEMPLATE}"')
    made.append(name)
    return url(name)


def drop(names: list[str]) -> None:
    with admin() as c:
        for n in names:
            c.execute(f'DROP DATABASE IF EXISTS "{n}" WITH (FORCE)')
