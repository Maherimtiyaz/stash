# Stash

Invite-only app for organising saved Instagram reels. People send reels to **@stash** in DMs; Stash files them, replies "Saved to Recipes ✓", and gives each member a web app to search, rediscover, pin and plan their saves.


## Documentation

| Document | For |
|---|---|
| [docs/go-live.html](docs/go-live.html) | Taking Stash live and starting to use it: an interactive checklist (open it in a browser) |
| [GO_LIVE.md](GO_LIVE.md) | The same steps as plain text |
| [docs/OVERVIEW.md](docs/OVERVIEW.md) | What Stash is, and how to run and adapt your own copy |
| [docs/DESIGN.md](docs/DESIGN.md) | Goals, decisions and trade-offs, product and brand design, risks |
| [docs/TECHNICAL.md](docs/TECHNICAL.md) | Architecture, components, data model, flows, security, configuration, operations, testing |
| [docs/APP_REVIEW.md](docs/APP_REVIEW.md) | Meta App Review kit |

## What's in here

| File | Job |
|---|---|
| `app/main.py` | FastAPI routes: Meta webhook, invite pages, admin API, serves the web app at `/app` |
| `app/api.py` | JSON API for the web app (`/api/v1/*`) |
| `app/library.py` | Search, boards, statuses, Rediscover, week plan |
| `app/instagram.py` | Webhook signature check, payload parser, Send API client (+ dry-run client) |
| `app/access.py` | Invites, users, one-time link codes, signed page links |
| `app/bot.py` | What to do with each DM (link, save, waitlist, help) |
| `app/worker.py` | Background worker: categorise saves, send queued replies with retries |
| `app/db.py`, `app/migrations/` | PostgreSQL connection pool, and numbered SQL migrations applied on start-up |
| `frontend/` | React + TypeScript web app (Vite): `src/views/` one file per tab, `src/components/Viewer.tsx` the save view, `src/components/ui.tsx` the reel card |
| `scripts/simulate.py` | Send signed fake webhooks to a running server |
| `scripts/seed_demo.py` | Fill a local database with a demo member and sample saves |
| `tests/` | Backend tests (pytest) |
| `frontend/e2e/` | Browser tests (Playwright) |
| `.github/workflows/tests.yml` | Runs all tests on GitHub |

## Run locally (no Meta account needed)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
IG_APP_SECRET=demo-secret IG_VERIFY_TOKEN=vt ADMIN_TOKEN=admin-demo .venv/bin/uvicorn app.main:create_app --factory --port 8000
```

With no `IG_ACCESS_TOKEN` the server runs in **dry-run**: replies are logged instead of sent.

1. Open http://localhost:8000/admin, sign in with `admin-demo`, create an invite.
2. Open the invite link, enter a name. The next page shows a code like `STASH-QD5YZW`.
3. Pretend to DM it, then share reels:

```bash
IG_APP_SECRET=demo-secret .venv/bin/python scripts/simulate.py code STASH-QD5YZW
```

```bash
IG_APP_SECRET=demo-secret .venv/bin/python scripts/simulate.py reel "15 min paneer wrap #recipe"
```

Tests:

```bash
.venv/bin/python -m pytest -q
```

Browser tests (start the real server on a fresh database and use the built app like a member would):

```bash
cd frontend && npm run build && npx playwright test
```

## Automatic checks on GitHub

`.github/workflows/tests.yml` runs on every pull request, every push to `main`, and on demand from the Actions tab:

| Job | What it checks |
|---|---|
| Backend tests | `pytest`: bot, API, security, reminders, import, DM commands, time zones |
| Web app | TypeScript typecheck and production build |
| Browser tests | The 23 Playwright tests in `frontend/e2e`, desktop and phone, against the real server. A failure uploads the report (screenshots, traces) as an artifact |

Each browser test creates its own demo member, so tests run in parallel without affecting each other. They act as Instagram by sending signed webhooks (`scripts/simulate.py`) and read the bot's replies from the database. The Instagram export used by the import test is made by `frontend/e2e/fixtures/make_export.py`.

## The web app

Four tabs on a floating dock, one library. Every save is drawn as a bold 9:16 "reel cover" (a colour and pattern per category, big title, stickers for planned day and reminder, a stamp once you've tried it).

- **Shelves**: every save is sorted automatically onto a shelf: Tech, Travel, Recipes, Gym & Fitness, Fashion, Health, Money, Books, Home (or Unsorted). Home shows one row per shelf with counts and "See all", or switch to "Newest". Tap a shelf chip to filter. If Stash picks the wrong shelf, move the save from its view. Sorting uses keyword rules in `app/categories.py`.
- **Search** (home): your whole stash as a wall of reels. Type what you remember and matching reels light up while the rest fade. Searches captions, creators, `#tags`, your notes and pile names. Filters: `in:Recipes` (also `in:gym`, `in:tech`, `in:food`), `in:"Goa trip"`, `by:@creator`, `is:todo`, `is:done`, plus one-tap chips. Results are grouped by shelf. Enter opens the first match. Type `/` for commands: `/tech`, `/travel`, `/gym`…, `/todo`, `/done`, `/random`, `/capsule`, `/piles`, `/plan`. "On this day" is pinned to the wall with a strip of tape.
- **Capsule**: forgotten to-try saves, one card at a time, with a postmark showing when you saved it. Drag the card or tap **Keep**, **Later** (back on Saturday) or **Let go**; arrow keys work too. A reviewed save returns after 30 days.
- **Piles**: each board is a fanned stack of its reels. Open a pile to see it as a Pinterest-style moodboard; create, rename and delete piles.
- **Plan**: the week. Drag a reel from "Someday" onto a day (or tap it, then tap a day). Drag a planned slip back to Someday to unplan it.

Opening a save shows it large next to everything you can do with it: **I tried it** (with a small confetti burst) or **Not for me**, day tickets for planning, **Nudge me** reminders, pile stickers (you can make a new pile right there) and a sticky note for your own note. Full screen on phones, a card on desktop. Light and dark themes follow the device.

**Sign-in:** the bot's welcome message and the `LIBRARY` command send a private link (`/app/?t=…`) that works **once, for 24 hours**. The app swaps it for a 30-day session, removes it from the address bar, and **Sign out** ends the session on the server. A used or expired link shows a clear message; send `LIBRARY` again for a new one.

### Run it locally

Build the frontend once (Node 18+), and the FastAPI server serves it at `/app`:

```bash
cd frontend && npm install && npm run build && cd ..
```

You need PostgreSQL 16 running locally. With Docker, this starts one:

```bash
docker run -d --name stash-pg -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres:16.6
```

```bash
docker exec stash-pg createdb -U postgres stash_demo
```

```bash
DATABASE_URL=postgresql://postgres:postgres@localhost/stash_demo .venv/bin/python scripts/seed_demo.py
```

```bash
DATABASE_URL=postgresql://postgres:postgres@localhost/stash_demo IG_APP_SECRET=demo-secret ADMIN_TOKEN=admin-demo .venv/bin/uvicorn app.main:create_app --factory --port 8000
```

Tests create a fresh database per test on the same server. Point them at it with `STASH_TEST_DATABASE_URL`, which defaults to `postgresql://postgres@127.0.0.1:5432/postgres`:

```bash
STASH_TEST_DATABASE_URL=postgresql://postgres:postgres@localhost/postgres .venv/bin/python -m pytest -q
```

Open the link that `seed_demo.py` printed. For frontend work with hot reload, keep the server running and start Vite in another terminal (it proxies `/api` to port 8000):

```bash
cd frontend && npm run dev
```

Then open `http://localhost:5173/app/?t=<token from the seed link>`.

### API

All routes need `Authorization: Bearer <token>`.

| Method | Path | Does |
|---|---|---|
| GET | `/api/v1/me` | Signed-in member |
| GET | `/api/v1/home` | Recent saves, "on this day", counts |
| GET | `/api/v1/categories` | Shelves in display order with counts |
| GET | `/api/v1/saves?q=` | Search (words + filters) |
| GET / PATCH / DELETE | `/api/v1/saves/{id}` | Read, change `progress` `note` `board_id` `plan_day` `remind_at` `category`, delete |
| GET / POST | `/api/v1/boards` | List, create |
| PATCH / DELETE | `/api/v1/boards/{id}` | Rename, delete (saves are kept) |
| GET | `/api/v1/rediscover` | Rediscover deck |
| POST | `/api/v1/saves/{id}/review` | `{"action": "keep" | "let_go" | "later"}` |
| GET | `/api/v1/plan?start=YYYY-MM-DD` | Week plan and someday pile |
| PATCH | `/api/v1/me` | Save the email for reminders and the time zone |
| GET | `/api/v1/reminders` | Channel status and upcoming reminders |
| POST | `/api/v1/import` | Upload Instagram's export (multipart `file`: ZIP, JSON or HTML) |
| GET | `/api/v1/imports` | Earlier imports |
| DELETE | `/api/v1/imports/{id}` | Undo an import |
| POST | `/api/v1/reminders/test` | Send a test through every channel |
| POST | `/api/v1/push/subscribe`, `/api/v1/push/unsubscribe` | Turn notifications on or off for a device |

## Connect real Instagram

1. Create a **Business or Creator** Instagram account for @stash.
2. developers.facebook.com → Create app → add **Instagram** → "API setup with Instagram login". Add the @stash account and generate a token (`IG_ACCESS_TOKEN`). Copy the app secret (`IG_APP_SECRET`).
3. Deploy this server on HTTPS. **[GO_LIVE.md](GO_LIVE.md)** walks through it step by step on Oracle Cloud's free server, with Docker and automatic HTTPS (`Dockerfile`, `deploy/`). For quick tests: `ngrok http 8000`.
4. In the app's Webhooks settings: callback `https://<your-domain>/webhooks/instagram`, verify token = `IG_VERIFY_TOKEN`, subscribe to **messages**.
   The token is renewed automatically every week (`app/tokens.py`): Instagram tokens last 60 days, and the worker swaps the current one for a fresh one, keeping it in the database. The admin page shows days left; pasting a new `IG_ACCESS_TOKEN` replaces the stored one on restart.
5. While the Meta app is in **development mode**, only Instagram accounts added as testers in the app's roles can trigger webhooks. That is enough for a private beta of a few friends. For more people, submit App Review for `instagram_business_manage_messages` (Advanced Access).
6. **First real test:** share a reel to @stash and look at the server log. Confirm the `ig_reel` attachment fields (`reel_video_id`, `title`, `url`) match `app/instagram.py`, and adjust the parser if Meta's payload differs.

## Commands in Instagram DMs

Type these to @stash in the same message as a reel, or right after it (Instagram often sends the reel and the text as two messages; follow-ups apply to the save from the last 15 minutes):

| Type | Does |
|---|---|
| `#goa-trip` | Puts it on the pile "Goa trip" (`#goatrip` and "Goa trip" match too), or makes the pile |
| `shelf gym`, `shelf:tech`, `in recipes` | Picks the shelf; the automatic guess won't override it |
| `remind sat 7pm` | Reminder. Also: `tonight`, `tomorrow`, `weekend`, `next week`, `in 3 days`, `in 2 hours`, `25 dec`, `25/12`, `at 7` |
| `plan tue` | Plans it for a day (same day words as above) |
| `done` / `skip` | Marks it tried / not for me |
| `note: book 2 days ahead` | Keeps a note. Other text sent with a reel is kept as its note too |
| `find pasta` | On its own: replies with the 3 best matches and links |
| `help` | Lists all of this |
| `human` | Hands the chat to a person: the operator is alerted, and the bot stays quiet to text for 12 hours (reels are still saved), or until `bot` |
| `delete my account` | Then `DELETE MY STASH` within 15 minutes: deletes the account and everything in it |

Combine freely: `#goa-trip remind sat 7pm note: 3rd café has the view`. The reply says what happened: `Saved to Travel ✓ · pile “Goa trip” · reminder Sat 28 Nov, 19:00 · note saved`. Re-sending a saved reel with commands updates it. Times are read in the member's time zone, which the web app sends with every request (`X-Timezone`) and the server remembers for DMs and reminders (`DEFAULT_TIMEZONE` until then). An unreadable time gets a reply with examples instead of a guess. Parsing is plain keyword rules in `app/commands.py`.

## Importing old saves

Instagram doesn't let apps read the Saved list, but it lets people download it. **Import from Instagram** (on Home, or `/import`) walks members through it:

1. Instagram → profile → ☰ → **Accounts Center** → **Your information and permissions** → **Download your information**.
2. **Download or transfer information** → the account → **Some of your information** → tick only **Saved**.
3. **Download to device**, date range **All time**, format **JSON** → **Create files**. Instagram emails when it's ready.
4. Drop the ZIP into Stash.

What happens (`app/importer.py`):
- Only `saved_posts` and `saved_collections` files are read, in memory. Media and everything else in the ZIP is ignored and never stored.
- Every saved post and reel is added with its creator and the date it was saved. Instagram **collections become piles** (an existing pile with the same name is reused).
- The export has no captions, so shelves are guessed from the collection name and creator (a "Recipes" collection, `@goadiaries`); the rest go to **Unsorted**, where members can move them.
- Duplicates are skipped, including links already sent to @stash. Importing the same file twice adds nothing.
- Imports send no DMs, and each one can be **undone** (its saves and any piles it created).
- The parser follows post links rather than one exact layout, so the current JSON format, an older one and the HTML export work. If Instagram changes the format again, `tests/test_import.py` shows the shapes it expects.
- Limits: 50 MB per upload (refused before reading if larger), 20 MB per file inside the ZIP, 20,000 saves per import, 6 uploads a minute.

## Reminders

Tap **Nudge me** on any save (Tonight, Saturday, Next week). When the time comes, the worker sends the reminder **once**, using the first channel that works:

1. **Instagram DM**, if the member messaged @stash in the last 24 hours. Instagram doesn't allow bot messages outside that window, and Stash keeps an hour's margin.
2. **Notifications** (Web Push) on every phone or computer where the member turned them on. On iPhone, Stash must first be added to the home screen (Share → Add to Home Screen).
3. **Email**, if the member saved an address.

DM and email links sign in once and open the save. A save already marked **tried** is skipped. The **Reminders** panel (bell in the top bar, or `/reminders`) shows each channel's state, lets members turn notifications on, save an email, send themselves a test, and see or clear upcoming reminders.

Without credentials both email and notifications run in **dry-run** mode (logged, not sent). To send for real, set:

| Variable | What |
|---|---|
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` | From `python scripts/make_secrets.py` |
| `VAPID_SUBJECT` | `mailto:you@your-domain` (push services contact this if something goes wrong) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | Any email provider's SMTP settings (Resend, Brevo, SendGrid, Postmark, Gmail with an app password…) |
| `MAIL_FROM` | Sender, e.g. `Stash <reminders@your-domain>` |

Notifications only work over **https**, so they start working once Stash is online.

## Time zones

The server runs on UTC, but everything calendar-based follows the member's own clock: Plan's "today" and week, **On this day**, Capsule's **Later** (Saturday 10:00 their time), and times in DM commands and replies. The app sends the device's time zone with each request, so it's right on the first visit and after travel. Reminders are stored and sent as exact UTC moments, so they fire at the right time wherever the member is.

## Security

| Protection | How |
|---|---|
| Sign-in links | Single-use, expire after 24 hours. Only SHA-256 hashes are stored. |
| Sessions | 30 days, ended by **Sign out** or when an admin turns the member off. Only hashes are stored. |
| Welcome-page links | Signed with an expiry (7 days) that can't be edited. |
| Rate limits | Per visitor and per minute: 10 sign-in link swaps, 10 invite submissions, 60 admin calls, 300 web app API calls. Over the limit → `429` with `Retry-After`. |
| Headers | `no-referrer` (links never leak to other sites), `nosniff`, no framing, strict Content-Security-Policy on the web app, no caching of API responses, HSTS in production. |
| Secrets | With `APP_ENV=production` the server won't start with weak or missing secrets and lists what to fix. |
| Admin token | Compared in constant time. Leave `ADMIN_TOKEN` empty to turn the admin panel off. |
| Test reminders | Limited to 5 a minute, since they send real messages. |

**Before going live**, generate secrets and paste them into your host's environment settings (never commit them):

```bash
python scripts/make_secrets.py
```

Also set `IG_APP_SECRET` from your Meta app, `PUBLIC_BASE_URL=https://your-domain`, and `TRUST_PROXY=1` if the app runs behind your host's proxy (Railway, Render and Fly.io all do), so limits apply per visitor instead of per proxy.

## Monitoring

All of this is in `app/monitor.py`. Setup steps are in [GO_LIVE.md](GO_LIVE.md#6-monitoring-15-minutes-free).

- **`/healthz`** answers 200 when all is well, and 503 when a member would notice a problem. It names the check: `database`, `messages` (stuck for 15 minutes), `reminders` (15 minutes late), `worker` (stalled) or `instagram_token` (under 10 days left). The waitlist's `/waitlist/healthz` checks its own database.
- **Alerts:** every ERROR log line, unhandled request error and failing health check becomes an alert to `ALERT_WEBHOOK_URL` (ntfy, Discord, Slack or any JSON webhook) and/or `ALERT_EMAIL`.
  - The same problem alerts at most once per `ALERT_EVERY_MINUTES` (30), with a count of repeats.
  - Emails, Instagram IDs and tokens are removed first.
  - The worker runs the health checks every 5 minutes.
- **Admin page:** a **Health** card shows the checks, the last alerts, and a **Send a test alert** button.
- **Backups:** `deploy/backup.sh` pings `BACKUP_PING_URL` (e.g. healthchecks.io) on success, and `/fail` on failure.

## Meta App Review

[docs/APP_REVIEW.md](docs/APP_REVIEW.md) is the kit for going beyond testers: the checklist, reviewer instructions, a screencast script, paste-ready text for each permission, data-handling answers and fixes for common rejections. `docs/app-icon-1024.png` is the app icon Meta asks for.

## Privacy, terms and deleting your data

- `/privacy`, `/terms` and `/data-deletion` are served by the product (`app/legal.py`), with no scripts.
- The pages name `OPERATOR_NAME` and give `CONTACT_EMAIL` for requests. Production won't start without `CONTACT_EMAIL`.
- Every number in the policy is tested against the code that enforces it (`tests/test_legal.py`): 30-day message records, 24-hour sign-in links, 30-day sessions, 14-day backups, the waitlist's 90 days and capped server logs.
- **Download my data:** **Account** in the app, or `GET /api/v1/me/export`. It's one JSON file, with no secrets in it.
- **Delete my account:** three ways, all immediate and complete (`app/account.py`):
  - **Account** in the app: type `DELETE MY STASH`. This calls `DELETE /api/v1/me` with `{"confirm": "DELETE MY STASH"}`.
  - On Instagram: `delete my account`, then `DELETE MY STASH` within 15 minutes.
  - By email.
- A test fails if a new table with a `user_id` column isn't covered by the deletion.
- People without an account can send `delete my data` to drop their Instagram waitlist spot.
- **Housekeeping:** the worker deletes message IDs and sent replies after 30 days.

## Home page and waitlist

The public home page (`/`) and its email waitlist are a **separate service** in [`waitlist/`](waitlist/README.md). It has its own code, `WAITLIST_*` settings, database, Docker image, tests and CI. Caddy sends it `/`, `/og.png` and `/waitlist/*`, and everything else comes here. It reaches the product only through the admin API, to create invites. `deploy/deploy.sh` rebuilds only the service whose code changed.

## How invite-only works

- Admin creates an invite (single-use or N uses, expiry) → link `/i/<code>`.
- Person opens it, enters a name → account created, invite use consumed (atomically).
- Welcome page shows a 30-minute code `STASH-XXXXXX`. They DM it to @stash.
- The webhook sees the code, links their Instagram sender ID (IGSID) to the account. From then on, anything they send is saved.
- Anyone else who DMs @stash gets "Stash is invite-only" and nothing is stored. Replying `WAITLIST` adds them to the admin waitlist, where one click DMs them an invite (Instagram only allows this within 24 h of their last message).
- Admin can cancel invites and turn members off at any time.

## Known limits of the prototype

- Categories come from keyword rules on the caption. Next step: fetch media, transcribe, and call an LLM in `worker.understand()`.
- PostgreSQL with an in-process worker thread, and write transactions taken one at a time (an advisory lock), which matches how the code was written for SQLite. Plenty for a private beta. For more traffic, move the check-then-write steps to row locks (`SELECT … FOR UPDATE`) and run the worker as its own process.
- Times are stored as ISO-8601 UTC text, which sorts and compares correctly. A later migration can move them to `timestamptz`.
- Rate limits are kept in memory, so they reset on restart and don't add up across several server processes. Use Redis when running more than one.
- Web Push subscriptions were tested with real encryption against a local endpoint, not yet on a real phone. Do that once the server is online.
- Search scans a member's saves in Python. Fine for thousands of saves; move to Postgres full-text search beyond that.
- Saves have no thumbnails yet; cards use a colour per category until media fetching exists.
