"""A member's own data: download all of it, or delete all of it.

Deleting is immediate and complete in the live database: every table that holds
something about the member is cleared in one transaction. Copies in the nightly
backups expire on their own within 14 days (deploy/backup.sh).

From Instagram, deleting takes two messages, so nobody loses their stash to a
typo: "delete my account", then "DELETE MY STASH" within 15 minutes.
"""
import json
from datetime import datetime, timedelta, timezone

from .db import Database, now

CONFIRM_PHRASE = "DELETE MY STASH"
CONFIRM_MINUTES = 15
REQUEST_WORDS = ("delete my account", "delete my data", "delete my stash", "delete account")

# What a member's data is, table by table. The export and the deletion both follow this list,
# so they can't drift apart: anything exported is deleted, and the other way round.
BY_USER = ["saves", "boards", "imports", "push_subscriptions", "sessions", "login_links", "link_codes"]


def export(db: Database, user_id: int) -> dict:
    """Everything Stash holds about this member, as JSON-ready data. Secrets stay out:
    sign-in links and sessions are only listed by date, never by token hash."""
    with db.connect() as c:
        user = c.execute("SELECT id, name, email, status, timezone, created_at FROM users WHERE id = %s", (user_id,)).fetchone()
        ig = c.execute("SELECT igsid, linked_at, last_message_at FROM ig_accounts WHERE user_id = %s", (user_id,)).fetchone()
        rows = lambda sql: [dict(r) for r in c.execute(sql, (user_id,))]
        data = {
            "exported_at": now(),
            "account": dict(user) if user else None,
            "instagram": dict(ig) if ig else None,
            "saves": rows("SELECT id, kind, url, caption, creator, category, tags, note, progress, board_id, plan_day, "
                          "remind_at, reminded_at, created_at FROM saves WHERE user_id = %s ORDER BY id"),
            "piles": rows("SELECT id, name, created_at FROM boards WHERE user_id = %s ORDER BY id"),
            "imports": rows("SELECT id, file_name, created_at, found, added, duplicates, undone_at FROM imports WHERE user_id = %s ORDER BY id"),
            "devices_with_notifications": rows("SELECT created_at FROM push_subscriptions WHERE user_id = %s ORDER BY created_at"),
            "sessions": rows("SELECT created_at, expires_at, last_seen_at, revoked_at FROM sessions WHERE user_id = %s ORDER BY created_at"),
        }
        if ig:
            data["messages_from_stash"] = [dict(r) for r in c.execute(
                "SELECT text, status, created_at FROM outbox WHERE igsid = %s ORDER BY id", (ig["igsid"],))]
    return data


def export_json(db: Database, user_id: int) -> str:
    return json.dumps(export(db, user_id), ensure_ascii=False, indent=2)


def delete(db: Database, user_id: int) -> dict:
    """Deletes the member and everything about them. Returns how much went, for the reply."""
    with db.tx() as c:
        user = c.execute("SELECT id, invite_code FROM users WHERE id = %s", (user_id,)).fetchone()
        if not user:
            return {"deleted": False}
        saves = c.execute("SELECT COUNT(*) FROM saves WHERE user_id = %s", (user_id,)).fetchone()[0]
        ig = c.execute("SELECT igsid FROM ig_accounts WHERE user_id = %s", (user_id,)).fetchone()
        for table in BY_USER:
            c.execute(f"DELETE FROM {table} WHERE user_id = %s", (user_id,))
        if ig:
            c.execute("DELETE FROM outbox WHERE igsid = %s", (ig["igsid"],))
            c.execute("DELETE FROM waitlist WHERE igsid = %s", (ig["igsid"],))
            c.execute("DELETE FROM handoffs WHERE igsid = %s", (ig["igsid"],))
            c.execute("DELETE FROM ig_accounts WHERE user_id = %s", (user_id,))
        c.execute("DELETE FROM users WHERE id = %s", (user_id,))
        # A single-use invite's note often names the person ("waitlist: priya@…"). Shared invites are left alone.
        c.execute("UPDATE invites SET note = '' WHERE code = %s AND max_uses = 1", (user["invite_code"],))
    return {"deleted": True, "saves": saves, "igsid": ig["igsid"] if ig else None}


def forget_stranger(db: Database, igsid: str) -> None:
    """Someone without an account asked to be forgotten: drop their waitlist entry and our replies to them."""
    with db.tx() as c:
        c.execute("DELETE FROM waitlist WHERE igsid = %s", (igsid,))
        c.execute("DELETE FROM outbox WHERE igsid = %s", (igsid,))
        c.execute("DELETE FROM handoffs WHERE igsid = %s", (igsid,))


def wants_deletion(text: str) -> bool:
    t = " ".join((text or "").lower().split())
    return any(t.startswith(w) for w in REQUEST_WORDS)


def is_confirmation(text: str) -> bool:
    return " ".join((text or "").upper().split()) == CONFIRM_PHRASE


def request(db: Database, user_id: int) -> None:
    with db.tx() as c:
        c.execute("UPDATE users SET delete_requested_at = %s WHERE id = %s", (now(), user_id))


def confirmed_in_time(user: dict) -> bool:
    at = user.get("delete_requested_at")
    if not at:
        return False
    return datetime.now(timezone.utc) - datetime.fromisoformat(at) <= timedelta(minutes=CONFIRM_MINUTES)


def purge_old(db: Database, days: int = 30) -> int:
    """Housekeeping the privacy policy promises: message IDs kept to ignore Instagram's retries,
    and the text of replies already sent, are deleted after `days`."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    with db.tx() as c:
        n = c.execute("DELETE FROM seen_messages WHERE seen_at < %s", (cutoff,)).rowcount
        n += c.execute("DELETE FROM outbox WHERE status <> 'pending' AND created_at < %s", (cutoff,)).rowcount
        n += c.execute("DELETE FROM handoffs WHERE requested_at < %s", (cutoff,)).rowcount
    return n
