# Stash waitlist

Stash's public home page and email waitlist, run as **its own service**, separate from the product in `app/`.

| | Waitlist (`waitlist/`) | Product (`app/`, `frontend/`) |
|---|---|---|
| Serves | `/`, `/og.png`, `/waitlist/*` | everything else |
| Code | `waitlist_service/`, imports nothing from `app/` (a test checks this) | |
| Settings | `WAITLIST_*` in `deploy/waitlist.env` | `deploy/.env` |
| Database | its own PostgreSQL database `stash_waitlist`, own login role (`WAITLIST_DATABASE_URL`) | database `stash`, role `stash` (`DATABASE_URL`) |
| Image | `waitlist/Dockerfile`, built from this folder only | root `Dockerfile` (ignores `waitlist/`) |
| Tests and CI | `waitlist/tests`, `.github/workflows/waitlist.yml` | `tests/`, `.github/workflows/tests.yml` |
| Deploy | `deploy/deploy.sh` rebuilds it only when `waitlist/` changed | rebuilt only when product code changed |

**The one connection to the product** is an HTTP call. **Invite** on the waitlist admin page asks the product for a single-use invite through its existing admin API (`POST /api/admin/invites`, with `WAITLIST_CORE_ADMIN_TOKEN`), then emails the link. If the product is down, the waitlist keeps taking signups and only the Invite button fails, with a clear message.

## What it does

- **Home page:** the Stash after-dark brand (the launch film's look), with no JavaScript and a Content-Security-Policy that allows no scripts. Animations are CSS and stop for reduced motion.
- **Joining:** an email plus an optional Instagram username. People see their place in line, and joining twice shows the same place. They get one confirmation email.
- **Admin:** `/waitlist/admin`, signed in with `WAITLIST_ADMIN_TOKEN`. It lists everyone in order, with an **Invite** button for each.
- **Its own data lifecycle:** people stay until they're invited, and their row is deleted `WAITLIST_FORGET_AFTER_DAYS` (90) days after that. By then the product holds their details, if they joined at all. People not yet invited are never deleted.
- **Protection:** a hidden-field bot trap; 6 joins a minute per visitor; a 16 KB body limit; no caching of answers. Production refuses to start with weak settings.

## Run and test locally

```bash
cd waitlist && pip install -r requirements.txt
```

```bash
uvicorn waitlist_service.app:create_app --factory --port 8100
```

```bash
WAITLIST_TEST_DATABASE_URL=postgresql://postgres:postgres@localhost/postgres python -m pytest -q
```

Each test gets its own fresh database on that server. Schema changes go in `waitlist_service/migrations/NNN_name.sql`.

To try **Invite** locally, also run the product on port 8000 and start the waitlist with `WAITLIST_CORE_URL=http://127.0.0.1:8000 WAITLIST_CORE_ADMIN_TOKEN=<the product's ADMIN_TOKEN> WAITLIST_ADMIN_TOKEN=<any 24+ characters>`.

## Settings

All of them are in [`deploy/waitlist.env.example`](../deploy/waitlist.env.example).

| Variable | What |
|---|---|
| `WAITLIST_PUBLIC_URL` | The site's `https://` address |
| `WAITLIST_IG_USERNAME` | The handle shown on the page |
| `WAITLIST_ADMIN_TOKEN` | Login for `/waitlist/admin` (24+ characters; empty turns it off) |
| `WAITLIST_CORE_URL`, `WAITLIST_CORE_ADMIN_TOKEN` | Where the product is (`http://stash:8000` in Docker) and its admin token, for invites |
| `WAITLIST_SMTP_HOST`, `_PORT`, `_USER`, `_PASSWORD`, `WAITLIST_MAIL_FROM` | Email. Empty host = logged, not sent |
| `WAITLIST_FORGET_AFTER_DAYS` | Days after an invite before the email is deleted (90) |
| `WAITLIST_JOINS_PER_MINUTE` | Per visitor (6) |
| `WAITLIST_DATABASE_URL` | Its own database: `postgresql://waitlist:PASSWORD@postgres:5432/stash_waitlist` (make_secrets.py prints it) |
| `WAITLIST_ENV`, `WAITLIST_TRUST_PROXY` | Set by the Dockerfile |
