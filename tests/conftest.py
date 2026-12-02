import pytest

from app.db import Database
from tests import pg


@pytest.fixture(scope="session", autouse=True)
def postgres_template():
    pg.drop([pg.TEMPLATE])
    with pg.admin() as c:
        c.execute(f'CREATE DATABASE "{pg.TEMPLATE}"')
    Database(pg.url(pg.TEMPLATE)).close()   # migrate once; each test copies it
    yield
    pg.drop([pg.TEMPLATE])


@pytest.fixture(autouse=True)
def close_databases():
    """Close every pool a test opened, then drop the databases it made."""
    yield
    for db in list(Database._open):
        db.close()
    pg.drop(pg.made)
    pg.made.clear()
