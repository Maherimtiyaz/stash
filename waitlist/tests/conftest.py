import pytest

from tests import pg
from waitlist_service.store import Store


@pytest.fixture(scope="session", autouse=True)
def postgres_template():
    pg.drop([pg.TEMPLATE])
    with pg.admin() as c:
        c.execute(f'CREATE DATABASE "{pg.TEMPLATE}"')
    Store(pg.url(pg.TEMPLATE)).close()
    yield
    pg.drop([pg.TEMPLATE])


@pytest.fixture(autouse=True)
def close_databases():
    yield
    while Store._open:
        Store._open.pop().close()
    pg.drop(pg.made)
    pg.made.clear()
