"""Background worker: understands saves and sends queued replies.

The classifier here is keyword rules so the prototype runs with no API keys. In the real
build, `understand()` is where media fetch, speech-to-text, OCR and an LLM call go; the
rest of the pipeline stays the same.
"""
import logging
import threading
import time

from datetime import date

from .categories import UNSORTED, guess
from .commands import day_label, shelf_label, tz_for, when_label
from .reminders import parse_when as parse_when_utc
from . import account
from .db import Database, now
from .instagram import Messenger

log = logging.getLogger("stash.worker")

def understand(caption: str, url: str) -> tuple[str, list[str]]:
    tags = [w.lstrip("#") for w in caption.split() if w.startswith("#")][:8]
    return guess(caption, url), tags


class Worker:
    def __init__(self, db: Database, messenger: Messenger, max_send_attempts: int = 5, reminders=None, default_tz: str = "UTC",
                 token_keeper=None):
        self.db = db
        self.token_keeper = token_keeper  # refreshes the Instagram token weekly (app/tokens.py)
        self.messenger = messenger
        self.reminders = reminders
        self.default_tz = default_tz
        self.max_attempts = max_send_attempts
        self._stop = threading.Event()
        self._next_housekeeping = 0.0
        self.last_tick = time.monotonic()   # /healthz reports a stalled worker when this gets old
        self.watchdog = None                # set by the app: runs the health checks and alerts
        self._next_watch = time.monotonic() + 60
        self._thread: threading.Thread | None = None

    def process_saves(self, limit: int = 20) -> int:
        with self.db.connect() as c:
            rows = c.execute(
                "SELECT s.*, a.igsid, u.timezone, b.name AS board_name FROM saves s "
                "JOIN ig_accounts a ON a.user_id = s.user_id JOIN users u ON u.id = s.user_id "
                "LEFT JOIN boards b ON b.id = s.board_id WHERE s.status = 'queued' ORDER BY s.id LIMIT %s", (limit,)
            ).fetchall()
        for r in rows:
            try:
                guessed, tags = understand(r["caption"], r["url"])
                category = r["category"] or guessed      # a shelf chosen by DM command wins over the guess
                with self.db.tx() as c:
                    c.execute(
                        "UPDATE saves SET category = %s, tags = %s, status = 'done', processed_at = %s WHERE id = %s",
                        (category, ",".join(tags), now(), r["id"]),
                    )
                    c.execute("INSERT INTO outbox(igsid, text, created_at) VALUES (%s,%s,%s)",
                              (r["igsid"], self._saved_text(r, category), now()))
            except Exception:
                log.exception("processing save %s failed", r["id"])
                with self.db.tx() as c:
                    c.execute("UPDATE saves SET status = 'failed' WHERE id = %s", (r["id"],))
        return len(rows)

    def _saved_text(self, r, category: str) -> str:
        """'Saved to Recipes ✓ · pile “Goa trip” · reminder Sat 28 Nov, 10:00'"""
        head = f"Saved to {shelf_label(category)} ✓" if category != UNSORTED else "Saved ✓ (couldn't pick a shelf yet)"
        tz = tz_for(r["timezone"], self.default_tz)
        extras = []
        if r["board_name"]:
            extras.append(f"pile “{r['board_name']}”")
        if r["remind_at"] and (when := parse_when_utc(r["remind_at"])):
            extras.append(f"reminder {when_label(when, tz)}")
        if r["plan_day"]:
            extras.append(f"planned for {day_label(date.fromisoformat(r['plan_day']))}")
        if r["progress"] == "done":
            extras.append("marked tried")
        if r["note"]:
            extras.append("note saved")
        return " · ".join([head, *extras])

    def flush_outbox(self, limit: int = 50) -> int:
        with self.db.connect() as c:
            rows = c.execute(
                "SELECT * FROM outbox WHERE status = 'pending' ORDER BY id LIMIT %s", (limit,)
            ).fetchall()
        sent = 0
        for r in rows:
            try:
                self.messenger.send_text(r["igsid"], r["text"])
                status, err = "sent", None
                sent += 1
            except Exception as e:  # network error, expired token, 24h window closed…
                status = "failed" if r["attempts"] + 1 >= self.max_attempts else "pending"
                err = str(e)[:300]
                log.warning("send to %s failed: %s", r["igsid"], err)
            with self.db.tx() as c:
                c.execute(
                    "UPDATE outbox SET status = %s, attempts = attempts + 1, last_error = %s WHERE id = %s",
                    (status, err, r["id"]),
                )
        return sent

    def housekeeping(self) -> None:
        """Once a day: delete old message IDs and sent replies, as the privacy policy says."""
        if time.monotonic() < self._next_housekeeping:
            return
        self._next_housekeeping = time.monotonic() + 24 * 3600
        try:
            if n := account.purge_old(self.db):
                log.info("housekeeping: deleted %d old message records", n)
        except Exception:
            log.exception("housekeeping failed")

    def tick(self) -> None:
        self.last_tick = time.monotonic()
        self.housekeeping()
        if self.watchdog and time.monotonic() >= self._next_watch:
            self._next_watch = time.monotonic() + 300   # every 5 minutes
            try:
                self.watchdog()
            except Exception:
                log.exception("health watchdog failed")
        if self.token_keeper:
            try:
                self.token_keeper.maybe_refresh()
            except Exception:
                log.exception("token refresh check failed")
        self.process_saves()
        if self.reminders:
            self.reminders.process_due()
        self.flush_outbox()  # after reminders, so reminder DMs go out in the same tick

    def start(self, interval: float = 1.0) -> None:
        def loop():
            while not self._stop.is_set():
                try:
                    self.tick()
                except Exception:
                    log.exception("worker tick failed")
                self._stop.wait(interval)
        self._thread = threading.Thread(target=loop, name="stash-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
