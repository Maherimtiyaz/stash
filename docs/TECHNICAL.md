# Stash: technical document

How Stash is built and run: the architecture, every component, the data model, the main flows, security,
privacy, configuration, deployment, operations and testing. It describes the code on `main` as of December 2026.

- What Stash is for, and why it's built this way: [DESIGN.md](DESIGN.md).
- An introduction for someone new: [OVERVIEW.md](OVERVIEW.md).
- Taking it live, step by step: [go-live.html](go-live.html) (open it in a browser) or [../GO_LIVE.md](../GO_LIVE.md).

---

## 1. Summary

Stash lets people save Instagram reels by sending them in a DM to an Instagram business account (e.g. `@stash`).
Each reel is filed onto a shelf (Travel, Recipes, Tech…), can go on a pile, gets reminders, and appears in a private
web app where it's searchable and can be planned into the week.

Instagram has no API for a person's Saved list. Stash works with what Meta allows:

1. the **Instagram Messaging API**: the DMs people send to the Stash account;
2. **Instagram's data download**: the person's export of their old saves, which they upload.

The system has two services behind one HTTPS front door, and one PostgreSQL server holding two separate databases:

| | Product (`app/`, `frontend/`) | Waitlist (`waitlist/`) |
|---|---|---|
| Does | Instagram bot, web app, reminders, admin, legal pages | Public home page, email waitlist, its admin |
| Code | Python (FastAPI) + React/TypeScript | Python (FastAPI), no JavaScript on its public page |
| Database | `stash` (role `stash`) | `stash_waitlist` (role `waitlist`) |
| Settings | `deploy/.env` | `deploy/waitlist.env` (all `WAITLIST_*`) |
| Size | ~3,600 lines of Python, 13 React files | ~820 lines of Python |

## 2. Architecture

### 2.1 System context

```mermaid
flowchart LR
  member([Member's phone<br/>Instagram app]) -- DMs a reel --> IG[(Instagram / Meta)]
  IG -- webhook: messages --> Caddy
  member -- opens the web app --> Caddy
  visitor([Visitor]) -- home page, waitlist --> Caddy
  admin([Operator]) -- /admin, /waitlist/admin --> Caddy
  subgraph Server [One server: Docker Compose]
    Caddy[Caddy<br/>HTTPS, routing] -- "/, /og.png, /waitlist/*" --> WL[Waitlist service]
    Caddy -- everything else --> P[Product service<br/>API + bot + worker]
    P --> PG[(PostgreSQL 16<br/>db: stash)]
    WL --> PG2[(PostgreSQL 16<br/>db: stash_waitlist)]
    WL -. "POST /api/admin/invites" .-> P
  end
  P -- Send API, token refresh --> IG
  P -- Web Push --> Push[(Browser push services)]
  P -- SMTP --> Mail[(Email provider)]
  WL -- SMTP --> Mail
  P -- alerts --> Alert[(ntfy / Discord / Slack)]
  Up[(UptimeRobot)] -- "/healthz" --> Caddy
  Cron[Nightly backup.sh] -- pg_dump --> PG
  Cron -- ping --> HC[(healthchecks.io)]
```

`stash` and `stash_waitlist` are two databases on the same Postgres container, each with its own login role.
Neither role can connect to the other's database.

### 2.2 Containers (`deploy/docker-compose.yml`)

| Container | Image | Role | Port |
|---|---|---|---|
| `caddy` | `caddy:2.8.4` | Automatic HTTPS (Let's Encrypt) for `STASH_DOMAIN`; path routing; request size limits | 80, 443 (public) |
| `stash` | built from the repo root `Dockerfile` (minus `waitlist/`) | The product: FastAPI app, the built React app at `/app`, background worker thread | 8000 (internal) |
| `waitlist` | built from `waitlist/Dockerfile` (that folder only) | Home page and email waitlist | 8100 (internal) |
| `postgres` | `postgres:16.6` | Two databases, two roles, created by `deploy/postgres/init.sh` on first start | 5432 (internal) |

Every container's log is capped at 3 × 5 MB. Services wait for Postgres to be healthy, and each applies its own
schema migrations on start.

**Routing (`deploy/Caddyfile`).** `/`, `/og.png` and `/waitlist/*` go to the waitlist, with a 16 KB body limit.
Everything else goes to the product, with a 55 MB body limit for export uploads.

### 2.3 Inside the product

```mermaid
flowchart TB
  subgraph HTTP [FastAPI app: app/main.py]
    WH["/webhooks/instagram<br/>verify signature"] --> Bot
    API["/api/v1/*<br/>member API: app/api.py"] --> Library & Access & Reminders & Importer & Account
    Pages["/i/{code}, /welcome, /admin,<br/>/privacy, /terms, /data-deletion"] --> Access & Legal
    Health["/healthz"] --> Monitor
    SPA["/app/*<br/>built React app"]
  end
  Bot[bot.py<br/>members, strangers, commands] --> Commands[commands.py<br/>DM command parser]
  Bot --> Access[access.py<br/>invites, link codes, sign-in, sessions]
  Bot --> Account[account.py<br/>export, delete]
  Worker[worker.py<br/>background thread, ~1 s tick] --> Cat[categories.py<br/>shelf rules]
  Worker --> Reminders[reminders.py<br/>DM → push → email]
  Worker --> Tokens[tokens.py<br/>weekly token renewal]
  Worker --> Monitor[monitor.py<br/>health, alerts]
  Worker --> Outbox[(outbox table)] --> IGSend[instagram.py<br/>Send API]
  Library[library.py<br/>search, piles, plan, capsule]
  Importer[importer.py<br/>Instagram export ZIP]
  Legal[legal.py]
  DB[(db.py<br/>psycopg pool + migrations)]
  Library & Access & Bot & Worker & Importer & Account --> DB
```

**Request path vs worker.** Webhooks do only cheap, safe work: verify the signature, dedupe the message ID, store
the save as `queued`, and queue any reply in `outbox`. They answer Meta in milliseconds. The worker thread does
the rest on each tick:
- sort queued saves onto shelves and write the "Saved to …" reply
- send due reminders
- flush the outbox to Instagram, with retries
- renew the Instagram token weekly
- run housekeeping daily
- run the health watchdog every 5 minutes

The worker runs inside the same process, so the server must run **one** uvicorn worker. The Dockerfile says so.

### 2.4 Code map

| File | Lines | Responsibility |
|---|---|---|
| `app/main.py` | 282 | App factory: wiring, webhook, invite/welcome/admin pages, legal routes, `/healthz`, crash reporting, admin APIs, serving `/app` |
| `app/api.py` | 211 | `/api/v1`: the member API used by the web app (bearer session token, `X-Timezone`) |
| `app/access.py` | 243 | Invites, Instagram link codes, signed welcome tokens, single-use sign-in links, 30-day sessions (hashes only) |
| `app/bot.py` | 258 | Handles each inbound DM: dedupe, strangers (invite-only, waitlist, forget), members (save reels, commands, find, help, handoff, deletion) |
| `app/commands.py` | 273 | Parses DM commands (`#pile`, `shelf`, `remind`, `plan`, `done`/`skip`, `note:`, `find`), times in the member's time zone |
| `app/categories.py` | 49 | Shelves and the keyword rules that guess one; aliases |
| `app/library.py` | 276 | Search, home, piles, Capsule (rediscover), week plan, edits; all scoped to the member |
| `app/importer.py` | 297 | Parses Instagram's export (JSON or HTML, ZIP), adds saves and collection piles, undo |
| `app/reminders.py` | 268 | Due reminders through DM (inside Instagram's 24 h window), Web Push, then email; channel status; test send |
| `app/worker.py` | 150 | The background loop: processing, reminders, outbox, token renewal, housekeeping, watchdog |
| `app/instagram.py` | 131 | Webhook signature check, payload parsing, Send API client |
| `app/tokens.py` | 135 | Keeps the Instagram token in the database and renews it weekly |
| `app/account.py` | 110 | Export everything about a member; delete everything; 30-day housekeeping |
| `app/monitor.py` | 182 | Health checks, alert sender (throttled, redacted), log handler, watchdog |
| `app/security.py` | 131 | Rate limits, security headers and CSPs, production start-up checks |
| `app/legal.py` | 231 | `/privacy`, `/terms`, `/data-deletion` |
| `app/pages.py` | 161 | Server-rendered invite, welcome, library and admin pages |
| `app/db.py` | 110 | PostgreSQL pool (psycopg 3), row type, migrations, write transactions |
| `app/config.py` | 84 | Settings from environment variables |
| `app/migrations/*.sql` | | `001_initial`, `002_account_deletion`, `003_human_handoff` |
| `frontend/src/` | | React 18 + TypeScript + Vite web app (see 2.5) |
| `waitlist/waitlist_service/` | | `app.py` (routes, CSP, rate limit), `page.py` (home page), `store.py` (its database), `outside.py` (email, invites, alerts), `admin.py`, `config.py` |
| `deploy/` | | Compose, Caddyfile, Postgres init, env examples, `deploy.sh`, `backup.sh`, `server-setup.sh` |
| `scripts/` | | `make_secrets.py`, `seed_demo.py` (demo data), `simulate.py` (signed fake webhooks) |

### 2.5 Web app (`frontend/`)

React 18 + TypeScript, built by Vite and served by the product at `/app`. It's installable as a home-screen app,
with a service worker for push notifications.

- **`App.tsx`:** the top bar (Reminders, Account, Sign out), the dock with four tabs, and the panels.
- **Views:**
  - **Search** (home): shelves of reel cards, the search box with `/` commands, and a By shelf / Newest switch.
  - **Capsule:** rediscover old saves, then Keep, Let go or Later.
  - **Piles:** stacks of piles, with a moodboard inside each.
  - **Plan:** drag saves onto days of the week.
- **Panels:** **Viewer** (one save: note, pile, plan, nudge), **Reminders** (channels, test, upcoming), **Import**
  (export upload, undo), **Account** (download my data, delete my account).
- **`api.ts`:** the API client. It keeps the session token in `localStorage`, and sends `X-Timezone` with every call.
- **`store.tsx`:** app state: the member, piles, a change counter that makes views refetch, and panel toggles.
- **`lib/push.ts`:** Web Push subscribe and unsubscribe. **`lib/format.ts`:** dates, labels and shelves.
- **Look:** the "sticker book" style: peach paper, ink outlines, hard shadows. Fonts are Unbounded, DM Sans and
  Caveat. Light and dark themes.

## 3. Data model

### 3.1 Product database (`stash`)

```mermaid
erDiagram
  invites ||--o{ users : "redeemed by"
  users ||--o| ig_accounts : "linked to"
  users ||--o{ link_codes : has
  users ||--o{ saves : owns
  users ||--o{ boards : owns
  users ||--o{ imports : made
  users ||--o{ sessions : "signed in"
  users ||--o{ login_links : has
  users ||--o{ push_subscriptions : has
  boards ||--o{ saves : "holds (optional)"
  imports ||--o{ saves : "brought in"
```

| Table | Key columns | Notes |
|---|---|---|
| `invites` | `code` PK, `max_uses`, `uses`, `expires_at`, `revoked`, `note` | Single- or multi-use. The note of a single-use invite is cleared when its member deletes their account |
| `users` | `id`, `name`, `email`, `invite_code`, `status` (active/revoked), `timezone`, `delete_requested_at` | |
| `ig_accounts` | `igsid` PK, `user_id` unique, `linked_at`, `last_message_at` | The IGSID is Instagram's per-app ID for the person. `last_message_at` drives the 24 h DM window |
| `link_codes` | `code`, `user_id`, `expires_at`, `used_at` | The `STASH-XXXXXX` code a member DMs to prove which Instagram is theirs (30 minutes) |
| `saves` | `id`, `user_id`, `item_key` (unique per user), `kind`, `url`, `caption`, `creator`, `category`, `tags`, `status`, `progress`, `note`, `board_id`, `plan_day`, `remind_at`, `reminded_at`, `remind_channel`, `reviewed_at`, `import_id` | Indexes on `(user_id, created_at)`, queued saves and due reminders |
| `boards` | `id`, `user_id`, `name` | Piles. Unique on `(user_id, lower(name))` |
| `imports` | `id`, `user_id`, counts, `boards_created` (JSON), `undone_at` | Lets an import be undone |
| `seen_messages` | `mid` PK, `seen_at` | Webhook idempotency. Deleted after 30 days |
| `outbox` | `id`, `igsid`, `text`, `status`, `attempts`, `last_error` | Replies waiting to be sent. Sent ones are deleted after 30 days |
| `login_links` / `sessions` | `token_hash` PK, `user_id`, expiry, `used_at` / `revoked_at` | SHA-256 hashes only. Links last 24 h and work once; sessions last 30 days |
| `push_subscriptions` | `endpoint` PK, `user_id`, keys | One per device |
| `waitlist` | `igsid` PK, `invited` | Strangers who DMed "WAITLIST" |
| `handoffs` | `igsid` PK, `requested_at` | "human" requests (the bot stays quiet for 12 h). Deleted after 30 days |
| `app_tokens` | `name` PK, `token`, `seed_hash`, expiry, `refreshed_at`, `last_error` | The live Instagram token and its renewal state |
| `schema_migrations` | `version`, `name`, `applied_at` | Which migration files have run |

Times are stored as ISO-8601 UTC text (`2026-12-09T09:30:00+00:00`). This sorts and compares correctly, and
matches what the API exchanges. A later migration can move them to `timestamptz`.

### 3.2 Waitlist database (`stash_waitlist`)

| Table | Columns | Notes |
|---|---|---|
| `signups` | `id`, `email` (unique, lower-case), `handle`, `created_at`, `invited_at`, `invite_url` | Your place in line = count of rows up to yours. Deleted `WAITLIST_FORGET_AFTER_DAYS` (90) after the invite |
| `schema_migrations` | | Its own migrations in `waitlist/waitlist_service/migrations/` |

### 3.3 Migrations and transactions

- **Migrations:** numbered SQL files, applied in order on start-up and recorded in `schema_migrations`. A Postgres
  advisory lock makes it safe when two processes start together. Never edit an applied file; add a new one.
- **Writes** (`db.tx()`) take one advisory lock, so they run one at a time. That keeps the code's check-then-write
  steps (redeeming an invite, using a sign-in link once) race-free, and a test proves it. **Reads**
  (`db.connect()`) run in parallel.
- **Rows** can be read by name, by position, or turned into a dict.

## 4. Key flows

### 4.1 Joining: invite → account → Instagram link

```mermaid
sequenceDiagram
  actor A as Admin
  actor M as New member
  participant P as Product
  participant IG as Instagram
  A->>P: POST /api/admin/invites (or the waitlist's Invite)
  P-->>A: https://…/i/CODE
  M->>P: GET /i/CODE, enter name (POST)
  P->>P: redeem invite (uses+1), create user
  P-->>M: 303 → /welcome?t=signed-token, shows STASH-ABC123 (valid 30 min)
  M->>IG: DM "STASH-ABC123" to @stash
  IG->>P: webhook (signed)
  P->>P: match link code → ig_accounts(igsid, user)
  P->>IG: reply "You're in!" + sign-in link to the app
```

### 4.2 Saving a reel

```mermaid
sequenceDiagram
  actor M as Member
  participant IG as Instagram
  participant P as Product (webhook)
  participant W as Worker
  M->>IG: share reel to @stash (+ optional "#goa-trip remind sat 7pm")
  IG->>P: POST /webhooks/instagram, X-Hub-Signature-256
  P->>P: verify HMAC · seen mid? · update DM window
  P->>P: insert save (queued), apply commands, queue hints
  P-->>IG: 200 (fast)
  W->>W: next tick: guess shelf (keyword rules), status = done
  W->>W: outbox ← "Saved to Travel ✓ · pile "Goa trip" · reminder Sat 19:00"
  W->>IG: Send API (retries up to 5 times)
```

- **Shares:** a share is a `ig_reel` attachment, a `share` or `ig_post` attachment, or an Instagram link in the
  text. Reels are deduped per member by `item_key`.
- **Follow-ups:** plain text within 15 minutes applies to the latest save. Plain text within 2 minutes of a reel
  becomes its note.

### 4.3 Reminders

Each worker tick takes due reminders (`remind_at ≤ now`, not yet sent, member active), and tries the channels in
order:

1. **Instagram DM**, if the member messaged within the last 24 h (with an hour of margin).
2. **Web Push**, to every subscribed device.
3. **Email**, if the member saved an address.

The links in DM and email sign the member in once and open the save. A save already marked "tried" is skipped. The
channel used, or `failed`, is recorded.

### 4.4 Signing in to the web app

1. The bot or a reminder creates a **sign-in link** (`l_…`, 24 h, single use, stored as a hash).
2. The app swaps it at `POST /api/v1/session` for a **session token** (`s_…`, 30 days, hash stored), kept in
   `localStorage`.
3. Every API call sends `Authorization: Bearer s_…`. Sign out revokes the session.

### 4.5 Importing old saves

The member uploads Instagram's "Download your information → Saved" ZIP (JSON or HTML).

- **What's read:** only the `saved_posts` and `saved_collections` files, in memory. Post links are followed
  rather than one exact layout.
- **Limits:** 50 MB upload, 20 MB per inner file, 20,000 saves, and a zip-bomb check.
- **What it creates:** collections become piles; shelves are guessed from the collection name and creator.
- **Repeats and undo:** duplicates are skipped, and the whole import can be undone.

### 4.6 Deleting an account

**Three ways in:**
- `DELETE /api/v1/me` with `{"confirm": "DELETE MY STASH"}` (Account panel);
- the DM `delete my account`, then `DELETE MY STASH` within 15 minutes;
- by email.

**What one transaction deletes:** saves, piles, imports, devices, sessions, sign-in links, link codes, the
Instagram link, the outbox, the waitlist entry, handoffs, and the user. A single-use invite's note is cleared.

A test fails if a new table with a `user_id` column isn't covered. `GET /api/v1/me/export` returns everything as
JSON, without token hashes.

### 4.7 Waitlist → invite

1. A visitor posts their email to `/` (with a honeypot field, 6 per minute per visitor) and sees their place in
   line.
2. One confirmation email goes out, if email is set up.
3. The admin presses **Invite** at `/waitlist/admin`. The waitlist calls the product's
   `POST /api/admin/invites` (over the internal Docker network, with `WAITLIST_CORE_ADMIN_TOKEN`), records the
   link, and emails it.

That HTTP call is the only coupling between the services. A test checks the waitlist imports no product code.

### 4.8 Human handoff

`human`, `talk to a person`, `agent` or `support`:
- Stash replies that a person will answer, and inserts a `handoffs` row.
- The operator gets an alert.
- For 12 hours the bot ignores plain text in that chat; reels are still saved.
- `bot` ends the handoff early.

Meta requires this escalation path for messaging apps.

## 5. Interfaces

### 5.1 Public and member HTTP routes (product)

| Route | Purpose |
|---|---|
| `GET/POST /webhooks/instagram` | Meta verification (`hub.challenge`), then signed message deliveries |
| `GET/POST /i/{code}` | Invite page; accept → account |
| `GET /welcome?t=` | The link code and next steps |
| `GET /library?t=` | Simple server-rendered library (fallback without the React build) |
| `GET /app/*` | The web app |
| `GET /privacy`, `/terms`, `/data-deletion` | Legal pages; no scripts |
| `GET /healthz` | 200 or 503 with `checks` (see 7.4) |

### 5.2 Member API (`/api/v1`, bearer session)

| Area | Routes |
|---|---|
| **Session** | `POST /session` (swap a sign-in link), `DELETE /session` |
| **Me** | `GET /me`, `PATCH /me` (email, time zone), `GET /me/export`, `DELETE /me` |
| **Saves** | `GET /home`, `GET /saves?q=`, `GET/PATCH/DELETE /saves/{id}`, `GET /categories` |
| **Piles** | `GET/POST /boards`, `PATCH/DELETE /boards/{id}` |
| **Capsule and plan** | `GET /rediscover`, `POST /saves/{id}/review`, `GET /plan?start=` |
| **Reminders** | `GET /reminders`, `POST /reminders/test`, `POST /push/subscribe`, `POST /push/unsubscribe` |
| **Import** | `POST /import`, `GET /imports`, `DELETE /imports/{id}` |

### 5.3 Admin API (`Authorization: Bearer ADMIN_TOKEN`)

| Area | Routes |
|---|---|
| **Invites** | `GET/POST /api/admin/invites`, `POST /api/admin/invites/{code}/revoke` |
| **Members** | `GET /api/admin/users`, `POST /api/admin/users/{id}/status` |
| **Instagram waitlist** | `GET /api/admin/waitlist`, `POST /api/admin/waitlist/{igsid}/invite` |
| **Token and health** | `GET /api/admin/instagram-token`, `GET /api/admin/health`, `POST /api/admin/alerts/test` |

### 5.4 Waitlist service

| Route | Purpose |
|---|---|
| `GET /` and `POST /` | Home page; join |
| `GET /og.png` | Share image |
| `GET /waitlist/healthz` | Database check: 200 or 503 |
| `GET /waitlist/admin`, `/waitlist/admin.js` | Its admin page |
| `GET /waitlist/api/signups`, `POST /waitlist/api/signups/{id}/invite` | Bearer `WAITLIST_ADMIN_TOKEN` |

### 5.5 Instagram DM commands

| Command | Does |
|---|---|
| Share a reel or post | Saves it |
| `#pile-name` | Puts it on a pile |
| `shelf gym` | Picks the shelf |
| `remind sat 7pm` | Sets a reminder (also `tonight`, `tomorrow`, `weekend`, `next week`, `in 3 days`, `25 dec`…) |
| `plan tue` | Plans it for a day |
| `done` / `skip` | Marks it tried / not for me |
| `note: …` | Adds a note |
| `find pasta` | Top 3 matches |
| `help` | Lists the commands |
| `LIBRARY` | A sign-in link to the app |
| `human` / `bot` | Hand the chat to a person / back to the bot |
| `delete my account` | Then `DELETE MY STASH` to confirm |

For strangers: `WAITLIST` (join the Instagram waitlist) and `delete my data` (forget them).

## 6. Security and privacy

### 6.1 Security

| Area | How |
|---|---|
| Webhooks | HMAC-SHA256 of the raw body with `IG_APP_SECRET`, compared in constant time. Each message ID is handled once |
| Sign-in | Single-use 24 h links; 30-day sessions; SHA-256 hashes stored; sign-out revokes. Welcome links are signed with `SECRET_KEY` and expire after 7 days |
| Admin | Bearer tokens compared in constant time; empty turns the admin off. Separate tokens for product and waitlist |
| Rate limits | Per visitor and minute. Sign-in swaps 10, invite accepts 10, admin 60, member API 300, test reminders 5, imports 6, waitlist joins 6. `429` with `Retry-After` |
| Headers | `nosniff`, `no-referrer`, `X-Frame-Options: DENY`, HSTS in production. CSPs: the app allows only its own scripts; home and legal pages allow no scripts; `no-store` on the API and on answers containing personal data |
| Input | Body size limits (1 MB, 60 MB for imports, 16 KB for the waitlist). Imports in memory with zip-bomb checks. Everything rendered is escaped |
| Start-up checks | `APP_ENV=production` refuses weak or missing values: `SECRET_KEY`, `ADMIN_TOKEN`, `IG_APP_SECRET`, `IG_VERIFY_TOKEN`, an https `PUBLIC_BASE_URL`, `DATABASE_URL` and `CONTACT_EMAIL`. The waitlist has the same for its settings |
| Isolation | Separate database roles per service, with CONNECT revoked from everyone else. Containers run as non-root users. Services aren't published to the host; only Caddy is |
| Secrets | Only in `deploy/*.env` (git-ignored), generated by `scripts/make_secrets.py`. The Instagram token is kept in the database to survive renewal. Request logging is turned down so URLs carrying the token aren't logged. Alerts strip emails, IDs and tokens |

### 6.2 Data lifecycle

| Data | Kept |
|---|---|
| Account, saves, piles, notes, reminders, devices, imports | Until the member deletes them or their account |
| Sent replies, message IDs, handoff notes | 30 days (worker housekeeping, daily) |
| Sign-in links / sessions | 24 hours / 30 days |
| Waitlist emails | Until invited, then 90 days |
| Backups | 14 days on the server |
| Container logs | 3 × 5 MB per container, rotated |

Each of these numbers is also stated on `/privacy`, and `tests/test_legal.py` checks that the code and the policy
agree.

## 7. Configuration, deployment and operations

### 7.1 Settings

**Product (`deploy/.env`):**

| Group | Settings |
|---|---|
| Address | `STASH_DOMAIN`, `PUBLIC_BASE_URL` |
| Database | `DATABASE_URL` |
| Secrets | `SECRET_KEY`, `ADMIN_TOKEN`, `IG_VERIFY_TOKEN`, `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` |
| Push | `VAPID_SUBJECT` |
| Instagram | `IG_APP_SECRET`, `IG_ACCESS_TOKEN` (empty = dry run), `IG_USERNAME`, `GRAPH_VERSION` |
| Time | `DEFAULT_TIMEZONE` |
| Email | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` |
| Legal | `OPERATOR_NAME`, `CONTACT_EMAIL` |
| Monitoring | `ALERT_WEBHOOK_URL`, `ALERT_EMAIL`, `ALERT_EVERY_MINUTES`, `BACKUP_PING_URL` |
| Set by the image | `APP_ENV=production`, `TRUST_PROXY=1`, `FRONTEND_DIST` |
| Local and tests only | `RATE_LIMITS`, `WORKER_ENABLED` |

**Waitlist (`deploy/waitlist.env`):**

| Group | Settings |
|---|---|
| Address and handle | `WAITLIST_PUBLIC_URL`, `WAITLIST_IG_USERNAME` |
| Database and admin | `WAITLIST_DATABASE_URL`, `WAITLIST_ADMIN_TOKEN` |
| Invites | `WAITLIST_CORE_URL`, `WAITLIST_CORE_ADMIN_TOKEN` |
| Email | `WAITLIST_SMTP_*`, `WAITLIST_MAIL_FROM` |
| Retention and limits | `WAITLIST_FORGET_AFTER_DAYS`, `WAITLIST_JOINS_PER_MINUTE` |
| Alerts | `WAITLIST_ALERT_WEBHOOK_URL` |

**Postgres (`deploy/postgres.env`):** `POSTGRES_PASSWORD`, `STASH_DB_PASSWORD`, `WAITLIST_DB_PASSWORD`. These are
read only when the volume is first created.

### 7.2 Hosting

The reference deployment is one Oracle Cloud Always Free VM (Ubuntu 24.04, ARM, 1 OCPU, 6 GB). `sslip.io` gives a
free hostname for HTTPS. Any Linux server with Docker works.

Serverless platforms such as Vercel don't fit: Stash needs an always-on process for the worker, plus Postgres.

### 7.3 Deploying (`deploy/deploy.sh`)

`git pull --ff-only`, then rebuild only what changed since each service was last deployed. The last deployed
commit per service is kept in `deploy/.deployed/`.

| Changed | Effect |
|---|---|
| `waitlist/` | Rebuild the waitlist only |
| Product paths (not `waitlist/`, `deploy/`, `.github/` or `*.md`) | Rebuild the product only |
| `deploy/Caddyfile` | `caddy reload` |
| Docs, tests or CI | Nothing |

Postgres is started first and waited on. Force a service with `deploy.sh product`, `waitlist` or `all`.

### 7.4 Monitoring

- **`/healthz`** (product) answers 200 when all is well, and 503 when a check fails:
  - `database` is down
  - `messages`: outbox pending over 15 minutes
  - `reminders`: over 15 minutes late
  - `worker`: no tick for 2 minutes
  - `instagram_token`: under 10 days left

  `/waitlist/healthz` checks the waitlist's own database. UptimeRobot polls both.
- **Alerts:** ERROR logs, unhandled request errors and failing watchdog checks go to `ALERT_WEBHOOK_URL` (ntfy,
  Discord, Slack or any JSON webhook) and/or `ALERT_EMAIL`. The same problem alerts at most once per 30 minutes,
  with a repeat count, and personal data is stripped first. The admin **Health** card shows the latest alerts and
  can send a test.
- **Backups:** `deploy/backup.sh` (cron, nightly) writes one `pg_dump` per database, keeps 14 days, and pings
  `BACKUP_PING_URL` (healthchecks.io) on success or `/fail` on failure.

### 7.5 Instagram token

`IG_ACCESS_TOKEN` seeds `app_tokens`. The worker swaps it for a fresh 60-day token once a week, after the first
24 hours, retrying hourly on failure, and warns when under 10 days are left. Pasting a new token is detected by its
hash and replaces the stored one. The admin page shows days left.

## 8. Testing and CI

| Suite | Count | Runs |
|---|---|---|
| Product (`pytest`, `tests/`) | 173 | Against real Postgres: a template database is migrated once, and each test gets a fresh copy (`STASH_TEST_DATABASE_URL`) |
| Waitlist (`cd waitlist && pytest`) | 16 | Its own Postgres databases (`WAITLIST_TEST_DATABASE_URL`); asserts it imports no product code |
| Browser (Playwright) | 25 | The real server on Postgres, desktop and Pixel 7: sign-in, saving, DM commands, tabs, import, reminders, account deletion |

**What the product suite covers:**
- the full DM flow through signed webhooks
- the API, including access between members
- commands and time zones
- reminders on every channel
- import formats, undo and limits
- security (rate limits, headers, start-up checks)
- token renewal
- monitoring and alert redaction
- account export and deletion completeness
- the handoff
- concurrent writes
- the legal pages' promises against the code

**CI** (GitHub Actions):
- `tests.yml` runs the product, web app build and browser jobs, each with a Postgres 16 service.
- `waitlist.yml` runs the waitlist's tests and builds its image, only when `waitlist/` changes.

The product workflow skips waitlist-only and docs-only changes.

## 9. Local development

**Start Postgres:**

```bash
docker run -d --name stash-pg -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres:16.6
```

```bash
docker exec stash-pg createdb -U postgres stash_demo
```

**Install everything:**

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
cd frontend && npm ci && npm run build && cd ..
```

**Seed demo data, then run the server:**

```bash
DATABASE_URL=postgresql://postgres:postgres@localhost/stash_demo .venv/bin/python scripts/seed_demo.py
```

```bash
DATABASE_URL=postgresql://postgres:postgres@localhost/stash_demo IG_APP_SECRET=demo-secret ADMIN_TOKEN=admin-demo .venv/bin/uvicorn app.main:create_app --factory --port 8000
```

`scripts/simulate.py` sends signed fake webhooks, so the bot can be tested without Instagram.

**Run the tests:**

```bash
STASH_TEST_DATABASE_URL=postgresql://postgres:postgres@localhost/postgres .venv/bin/python -m pytest -q
```

## 10. Known limits and the path to scale

| Limit today | When it matters | Next step |
|---|---|---|
| Shelves come from keyword rules | Always: accuracy | An LLM step in `worker.understand()` reading caption and creator |
| No real thumbnails | Visual polish | Meta oEmbed (needs its own approval) |
| Writes take one lock | Hundreds of writes a second | Row locks (`SELECT … FOR UPDATE`) or conditional updates; drop the global lock |
| Worker inside the web process | More than one server process | A separate worker process (the outbox and queued saves already work as a queue) |
| Rate limits in memory | More than one server process | Redis |
| Search in Python | Tens of thousands of saves per member | Postgres full-text search |
| Times as text | Date arithmetic in SQL | Migrate to `timestamptz` |
| One VM | High availability | Managed Postgres, two app instances behind the proxy |
