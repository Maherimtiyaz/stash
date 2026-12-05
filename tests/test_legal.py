"""The privacy policy, terms and deletion page: served safely, and true to what the code does."""
import inspect
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import account, legal
from app.access import Access
from app.config import Settings
from app.instagram import DryRunMessenger
from app.main import create_app
from tests.pg import fresh_db

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def client():
    s = Settings(database_url=fresh_db(), worker_enabled=False, operator_name="Example Studio",
                 contact_email="privacy@stash.example", ig_username="stash")
    with TestClient(create_app(s, DryRunMessenger())) as c:
        yield c


@pytest.mark.parametrize("path, heading", [("/privacy", "Privacy policy"), ("/terms", "Terms"), ("/data-deletion", "Delete your data")])
def test_pages_are_public_and_script_free(client, path, heading):
    r = client.get(path)
    assert r.status_code == 200 and f"<h1>{heading}</h1>" in r.text
    assert "Example Studio" in r.text or path == "/data-deletion"
    assert "mailto:privacy@stash.example" in r.text or path == "/terms" and "privacy@stash.example" in r.text
    csp = r.headers["content-security-policy"]
    assert "default-src 'none'" in csp and "script" not in csp and "<script" not in r.text
    for other in ("/privacy", "/terms", "/data-deletion"):
        assert f"href='{other}'" in r.text                       # every page links to the others


def test_deletion_page_confirms_after_deleting(client):
    assert "Your account is deleted" in client.get("/data-deletion?done=1").text
    assert "Your account is deleted" not in client.get("/data-deletion").text


def test_contact_is_required_in_production():
    from app.security import secret_problems
    s = Settings(secret_key="k" * 40, app_secret="x", verify_token="v" * 20, public_base_url="https://x",
                 database_url="postgresql://stash:pw@postgres/stash")
    assert any("CONTACT_EMAIL" in p for p in secret_problems(s))
    s.contact_email = "privacy@stash.example"
    assert secret_problems(s) == []


def test_invite_page_asks_for_agreement(client):
    inv = client.app.state.access.create_invite("x")
    r = client.get(f"/i/{inv['code']}")
    assert "href='/terms'" in r.text and "href='/privacy'" in r.text


# ---- The policy's promises, checked against the code that keeps them ----
POLICY = legal.privacy_page("", "", "stash")
DELETION = legal.deletion_page("", "", "stash")


def test_message_records_are_kept_30_days():
    assert inspect.signature(account.purge_old).parameters["days"].default == 30
    assert "30 days after sending" in POLICY and re.search(r"Message IDs.*?30 days", POLICY, re.S)


def test_sign_in_lifetimes():
    assert Access.LOGIN_LINK_HOURS == 24 and Access.SESSION_DAYS == 30
    assert "Links expire in 24 hours, sessions in 30 days" in POLICY


def test_backups_are_kept_14_days():
    assert "-mtime +14 -delete" in (ROOT / "deploy/backup.sh").read_text()
    assert "deleted after 14 days" in POLICY and "within 14 days" in DELETION


def test_waitlist_emails_go_90_days_after_invite():
    cfg = (ROOT / "waitlist/waitlist_service/config.py").read_text()
    assert "forget_after_days: int = 90" in cfg and "Deleted 90 days after you're invited" in POLICY


def test_logs_are_capped():
    compose = (ROOT / "deploy/docker-compose.yml").read_text()
    assert 'max-size: "5m"' in compose and compose.count("logging: *logging") == 4
    assert "rotating log" in POLICY


def test_deletion_steps_match_the_bot():
    assert account.CONFIRM_PHRASE == "DELETE MY STASH" and account.CONFIRM_MINUTES == 15
    assert "<code>DELETE MY STASH</code> within 15 minutes" in DELETION
    assert account.wants_deletion("delete my account") and account.wants_deletion("delete my data")


def test_alerts_are_redacted_as_promised():
    from app import monitor
    assert "emails, Instagram IDs and tokens removed" in POLICY
    out = monitor.redact("priya@example.com 1790000000000001 s_AbCdEf1234567890xyz")
    assert "@" not in out and "1790000000000001" not in out and "s_AbCd" not in out
