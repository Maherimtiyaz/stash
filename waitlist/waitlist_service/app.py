"""The waitlist service: Stash's public home page and its email waitlist.

It runs on its own (its own process, database, settings and Docker image) and shares
no code with the core product in app/. Caddy sends it /, /og.png and /waitlist/*;
everything else goes to the product. Run locally:

    cd waitlist && uvicorn waitlist_service.app:create_app --factory --port 8100
"""
import asyncio
import hmac
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse

from .admin import ADMIN_HTML, ADMIN_JS
from .config import Settings
from .outside import CoreInvites, DryRunMailer, SmtpMailer, WebhookAlerts
from .page import landing_page
from .store import InputError, Store

log = logging.getLogger("waitlist")
OG_IMAGE = Path(__file__).parent / "static" / "og.png"

# The home page has no scripts at all; the admin page loads one file from here.
HOME_CSP = ("default-src 'none'; style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
            "img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
ADMIN_CSP = ("default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; "
             "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


def create_app(settings: Settings | None = None, mailer=None, invites=None) -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    s = settings or Settings.from_env()
    problems = s.problems()
    if problems and s.is_production:
        raise RuntimeError("Waitlist refusing to start in production:\n- " + "\n- ".join(problems))
    for p in problems:
        log.warning("Not safe for a live server: %s", p)
    store = Store(s.database_url)
    wl_log = logging.getLogger("waitlist")
    for h in [h for h in wl_log.handlers if isinstance(h, WebhookAlerts)]:
        wl_log.removeHandler(h)
    alerts = WebhookAlerts(s.alert_webhook_url)
    wl_log.addHandler(alerts)
    if mailer is None:
        mailer = (SmtpMailer(s.smtp_host, s.smtp_port, s.smtp_user, s.smtp_password, s.mail_from or s.smtp_user, s.smtp_starttls)
                  if s.smtp_host else DryRunMailer())
    if invites is None and s.core_url:
        invites = CoreInvites(s.core_url, s.core_admin_token)

    async def forget_daily():
        while True:
            try:
                if n := store.forget(s.forget_after_days):
                    log.info("forgot %d people invited more than %d days ago", n, s.forget_after_days)
            except Exception:
                log.exception("forgetting old signups failed")
            await asyncio.sleep(24 * 3600)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(forget_daily())
        yield
        task.cancel()
        store.close()

    app = FastAPI(title="Stash waitlist", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store, app.state.mailer, app.state.alerts = store, mailer, alerts
    hits: dict[str, deque] = defaultdict(deque)

    def visitor(request: Request) -> str:
        fwd = request.headers.get("x-forwarded-for", "") if s.trust_proxy else ""
        return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "unknown")

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if request.method == "POST" and path == "/":
            q, t = hits[visitor(request)], time.monotonic()
            while q and q[0] <= t - 60:
                q.popleft()
            if len(q) >= s.joins_per_minute:
                return PlainTextResponse("Too many tries. Wait a minute and try again.", status_code=429,
                                         headers={"Retry-After": str(int(q[0] + 60 - t) + 1)})
            q.append(t)
            if len(hits) > 50_000:
                hits.clear()
        length = request.headers.get("content-length", "")
        if length.isdigit() and int(length) > 16 * 1024:
            return PlainTextResponse("Request too large.", status_code=413)
        response = await call_next(request)
        h = response.headers
        h.setdefault("X-Content-Type-Options", "nosniff")
        h.setdefault("Referrer-Policy", "no-referrer")
        h.setdefault("X-Frame-Options", "DENY")
        if path == "/":
            h.setdefault("Content-Security-Policy", HOME_CSP)
        elif path.startswith("/waitlist/"):
            h.setdefault("Content-Security-Policy", ADMIN_CSP)
        if request.method == "POST" or path.startswith("/waitlist/api/"):
            h.setdefault("Cache-Control", "no-store")
        if s.is_production:
            h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    # ------------------------------------------------------------------ public
    @app.get("/", response_class=HTMLResponse)
    def home():
        return landing_page(s.ig_username, base_url=s.public_url)

    def confirm(email: str, position: int) -> None:
        try:
            mailer.send(email, "You're on the Stash waitlist",
                        f"You're #{position} in line for Stash.\n\n"
                        "Stash keeps the reels you save on Instagram sorted, searchable and ready when you planned "
                        "them. We let people in in small batches, and we'll email you once, at this address, when your "
                        f"invite is ready.\n\n{s.public_url}/\n")
        except Exception:
            log.exception("confirmation email failed")

    @app.post("/", response_class=HTMLResponse)
    def join(tasks: BackgroundTasks, email: str = Form(""), handle: str = Form(""), website: str = Form("")):
        if website:  # the hidden field only bots fill in
            return RedirectResponse("/", status_code=303)
        try:
            joined = store.join(email, handle)
        except InputError as e:
            return HTMLResponse(landing_page(s.ig_username, error=str(e), email=email[:254], handle=handle[:31],
                                             base_url=s.public_url), status_code=400)
        if not joined["already"]:
            tasks.add_task(confirm, joined["email"], joined["position"])
        return landing_page(s.ig_username, joined=joined, base_url=s.public_url)

    @app.get("/og.png", include_in_schema=False)
    def og():
        return FileResponse(OG_IMAGE, media_type="image/png")

    @app.get("/waitlist/healthz")
    def health():
        """For uptime monitors: 503 when the database can't be reached."""
        try:
            with store.pool.connection(timeout=5) as c:
                c.execute("SELECT 1")
            db = "ok"
        except Exception:  # noqa: BLE001
            db = "down"
            log.error("waitlist database can't be reached")
        body = {"ok": db == "ok", "database": db, "email": mailer.configured, "invites": invites is not None}
        return JSONResponse(body, status_code=200 if db == "ok" else 503, headers={"Cache-Control": "no-store"})

    # ------------------------------------------------------------------ admin
    def admin(authorization: str = Header("")):
        if not s.admin_token or not hmac.compare_digest(authorization.encode(), f"Bearer {s.admin_token}".encode()):
            raise HTTPException(401, "admin token required")

    @app.get("/waitlist/admin", response_class=HTMLResponse)
    def admin_page():
        return ADMIN_HTML

    @app.get("/waitlist/admin.js", include_in_schema=False)
    def admin_js():
        return PlainTextResponse(ADMIN_JS, media_type="text/javascript")

    @app.get("/waitlist/api/signups", dependencies=[Depends(admin)])
    def signups():
        return {"signups": store.list(), "can_invite": invites is not None}

    @app.post("/waitlist/api/signups/{signup_id}/invite", dependencies=[Depends(admin)])
    def invite(signup_id: int):
        row = store.get(signup_id)
        if not row:
            raise HTTPException(404, "not on the waitlist")
        if invites is None:
            raise HTTPException(409, "Inviting is off: set WAITLIST_CORE_URL and WAITLIST_CORE_ADMIN_TOKEN.")
        try:
            url = invites.create(f"waitlist: {row['email']}")
        except Exception as e:
            log.warning("invite for signup %s failed: %s", signup_id, e)
            raise HTTPException(502, "The product didn't make an invite. Is it running, and is the token right?")
        store.mark_invited(signup_id, url)
        emailed = False
        try:
            mailer.send(row["email"], "Your Stash invite is ready ✦",
                        "Your spot on Stash is ready.\n\n"
                        f"Open this link to join (it works once, within 14 days):\n{url}\n\n"
                        "It takes a minute: you'll send a short code to @" + s.ig_username + " on Instagram, and from "
                        "then on any reel you share with it is saved, sorted and searchable.\n")
            emailed = mailer.configured
        except Exception:
            log.exception("invite email failed")
        return {"url": url, "emailed": emailed}

    return app
