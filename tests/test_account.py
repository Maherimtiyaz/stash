"""Downloading and deleting your data: from the web app, from Instagram, and housekeeping."""
from datetime import datetime, timedelta, timezone

import pytest

from app import account
from scripts.simulate import build
from tests.test_api import api, session_for  # noqa: F401  (the signed-in member fixture)
from tests.test_flow import ALICE, ADMIN, drain, onboard, send

BOB = "1790000000000002"
PHRASE = {"confirm": "DELETE MY STASH"}


def count(app, sql, *args):
    with app.state.db.connect() as c:
        return c.execute(sql, args).fetchone()[0]


def test_export_has_my_data_and_no_secrets(api):
    client, app = api
    client.post("/api/v1/boards", json={"name": "Goa trip"})
    r = client.get("/api/v1/me/export")
    assert r.status_code == 200 and "my-stash.json" in r.headers["content-disposition"]
    data = r.json()
    assert data["account"]["name"] == "Alice" and data["instagram"]["igsid"] == ALICE
    assert len(data["saves"]) == 3 and data["piles"][0]["name"] == "Goa trip"
    assert data["messages_from_stash"] and data["sessions"]
    assert "token_hash" not in r.text and "p256dh" not in r.text


def test_delete_needs_the_exact_phrase(api):
    client, app = api
    for body in ({}, {"confirm": "yes"}, {"confirm": "delete"}):
        r = client.request("DELETE", "/api/v1/me", json=body)
        assert r.status_code == 400 and "DELETE MY STASH" in r.json()["detail"]
    assert count(app, "SELECT COUNT(*) FROM users") == 1


def test_deleting_removes_everything_and_signs_out(api):
    client, app = api
    me = client.get("/api/v1/me").json()["id"]
    client.post("/api/v1/boards", json={"name": "Goa trip"})
    # Bob is another member, and must be untouched.
    _, bob_token = onboard(client, app, name="Bob", sender=BOB)
    send(client, build(BOB, "reel", "Bob's pasta #recipe"))
    app.state.worker.tick()
    invite = count(app, "SELECT invite_code FROM users WHERE id = %s", me)

    r = client.request("DELETE", "/api/v1/me", json={"confirm": " delete my  stash "})   # case and spaces don't matter
    assert r.json() == {"deleted": True, "saves": 3}
    for table in account.BY_USER + ["ig_accounts"]:
        assert count(app, f"SELECT COUNT(*) FROM {table} WHERE user_id = %s", me) == 0, table
    assert count(app, "SELECT COUNT(*) FROM users WHERE id = %s", me) == 0
    assert count(app, "SELECT COUNT(*) FROM outbox WHERE igsid = %s", ALICE) == 0
    assert count(app, "SELECT note FROM invites WHERE code = %s", invite) == ""        # "Alice" was in it
    assert client.get("/api/v1/me").status_code == 401                                   # the session is gone
    assert count(app, "SELECT COUNT(*) FROM saves") == 1                                 # Bob's save stays
    # A reel from Alice's Instagram is now a stranger's: not stored.
    assert send(client, build(ALICE, "reel", "after deletion")).json()["outcomes"] == ["invite-only"]


def test_every_table_with_member_data_is_deleted():
    """A new table with a user_id column must be added to account.BY_USER, or deletion would miss it."""
    from tests.pg import fresh_db
    from app.db import Database
    db = Database(fresh_db())
    with db.connect() as c:
        tables = {r[0] for r in c.execute(
            "SELECT table_name FROM information_schema.columns WHERE column_name = 'user_id' AND table_schema = 'public'")}
    assert tables <= set(account.BY_USER) | {"ig_accounts"}, tables - set(account.BY_USER)


@pytest.fixture
def dm(api):
    client, app = api
    m = app.state.messenger

    def say(text, sender=ALICE):
        outcome = send(client, build(sender, "text", text)).json()["outcomes"][0]
        return outcome, drain(app, m)[-1]
    return client, app, say


def test_deleting_from_instagram_asks_then_confirms(dm):
    client, app, say = dm
    outcome, reply = say("delete my account")
    assert outcome == "delete-requested" and "all 3 saves" in reply and "DELETE MY STASH" in reply
    outcome, reply = say("DELETE MY STASH")
    assert outcome == "deleted" and "deleted" in reply
    assert count(app, "SELECT COUNT(*) FROM users") == 0 and count(app, "SELECT COUNT(*) FROM saves") == 0
    assert count(app, "SELECT COUNT(*) FROM ig_accounts") == 0


def test_confirming_without_asking_or_too_late_deletes_nothing(dm):
    client, app, say = dm
    assert say("DELETE MY STASH")[0] == "delete-not-requested"
    say("delete my data")
    with app.state.db.tx() as c:
        c.execute("UPDATE users SET delete_requested_at = %s",
                  ((datetime.now(timezone.utc) - timedelta(minutes=16)).isoformat(timespec="seconds"),))
    assert say("DELETE MY STASH")[0] == "delete-not-requested"
    assert count(app, "SELECT COUNT(*) FROM users") == 1


def test_strangers_can_ask_to_be_forgotten(dm):
    client, app, say = dm
    assert say("WAITLIST", sender=BOB)[0] == "waitlisted"
    outcome, reply = say("delete my data", sender=BOB)
    assert outcome == "forgotten" and "deleted" in reply
    assert count(app, "SELECT COUNT(*) FROM waitlist") == 0


def test_help_mentions_deleting(dm):
    _, _, say = dm
    assert "delete my account" in say("help")[1]


def test_housekeeping_forgets_old_message_ids_and_sent_replies(api):
    client, app = api
    old = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat(timespec="seconds")
    with app.state.db.tx() as c:
        c.execute("UPDATE seen_messages SET seen_at = %s", (old,))
        c.execute("UPDATE outbox SET created_at = %s", (old,))
        c.execute("INSERT INTO outbox(igsid, text, status, created_at) VALUES ('x', 'still to send', 'pending', %s)", (old,))
    assert account.purge_old(app.state.db) > 0
    assert count(app, "SELECT COUNT(*) FROM seen_messages") == 0
    assert count(app, "SELECT COUNT(*) FROM outbox") == 1          # pending messages are never dropped


def test_human_handoff_quiets_the_bot_and_alerts(dm):
    client, app, say = dm
    hook = []
    app.state.alerter.url, app.state.alerter._q = "https://example.com/hook", None
    app.state.alerter._send = lambda title, detail: hook.append(title)
    outcome, reply = say("Talk to a human!")
    assert outcome == "handed-to-human" and "A person from Stash will reply" in reply
    assert hook == ["Someone asked to talk to a person on Instagram"]
    # While a person handles the chat, the bot doesn't answer plain text, but reels are still saved.
    assert send(client, build(ALICE, "text", "hello?")).json()["outcomes"] == ["with-human"]
    assert send(client, build(ALICE, "reel", "Saved during handoff")).json()["outcomes"] == ["queued"]
    drain(app, app.state.messenger)                         # the reel's own "Saved" reply
    outcome, reply = say("bot")
    assert outcome == "bot-resumed" and "I'm back" in reply
    assert say("help")[0] == "help"


def test_handoff_expires_and_works_for_strangers(dm):
    client, app, say = dm
    assert say("human", sender=BOB)[0] == "handed-to-human"
    assert send(client, build(BOB, "text", "anyone there")).json()["outcomes"] == ["with-human"]
    with app.state.db.tx() as c:
        c.execute("UPDATE handoffs SET requested_at = %s", ((datetime.now(timezone.utc) - timedelta(hours=13)).isoformat(),))
    assert send(client, build(BOB, "text", "anyone there")).json()["outcomes"] == ["invite-only"]
    say("human", sender=BOB)
    account.forget_stranger(app.state.db, BOB)              # deleting a stranger's data clears the handoff too
    assert count(app, "SELECT COUNT(*) FROM handoffs WHERE igsid = %s", BOB) == 0
