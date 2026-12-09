# Stash: overview

**Stash keeps the Instagram reels you save organised, findable and remembered.** You share a reel to an Instagram
account (like `@stash`) the way you'd send it to a friend. Stash files it on a shelf, lets you find it again in a
second, and brings it back on the day you planned.

This page is for anyone who wants to understand Stash or run their own copy: for yourself, your friends, a club or
a community. Setting up takes about two hours and costs nothing at small scale.

---

## How it works for a member

1. **Join.** Open an invite link, enter your name, and send the code it shows (`STASH-ABC123`) to the Stash
   account on Instagram. That links your Instagram to Stash.
2. **Save.** On any reel, tap the paper plane → the Stash account → Send. Stash replies "Saved to Travel ✓".
   Optionally add, in the same message or right after:
   - `#goa-trip`: put it on a pile
   - `remind sat 7pm`: get a nudge
   - `plan tue`: plan it for a day
   - `note: book ahead`: keep a note
   - `done`: mark it tried
3. **Find and use it.** Open your library (send `LIBRARY` for a link) to:
   - **Search** every save by a word, place, creator or shelf.
   - **Plan** the week by dragging saves onto days.
   - **Group** saves into **piles** with a moodboard.
   - **Rediscover** old ones in the **Capsule**.

   It installs on your phone's home screen.
4. **Bring your history.** Upload Instagram's own download of your saved posts. Your collections become piles.
5. **Stay in control.** Download all your data or delete your account at any time, from the app or by sending
   `delete my account`. Send `human` to reach a person.

## What's inside

| Part | What it is |
|---|---|
| **The bot** | Listens to messages sent to your Instagram business account (through Meta's official Messaging API), saves reels, understands simple commands, sends confirmations and reminders |
| **The web app** | A private, installable app for each member: search, shelves, piles, a week plan, a capsule, reminders, import, account |
| **The home page** | A public page explaining Stash, with an email waitlist, run as a separate small service |
| **Admin pages** | For the operator: invites, members, the waitlist, the Instagram token, health and alerts |
| **Privacy pages** | A privacy policy, terms and data-deletion instructions that describe exactly what the code does |
| **Operations** | One command to deploy and update, nightly backups, health checks and phone alerts |

It's built with Python (FastAPI), React, PostgreSQL and Docker, behind Caddy for automatic HTTPS. The details are
in [TECHNICAL.md](TECHNICAL.md), and the reasoning in [DESIGN.md](DESIGN.md).

## What Stash can and can't do

- **It only sees what people send it.** Instagram has no API for anyone's Saved list, so Stash can't read your
  account, feed or saves. That's by design and keeps it private.
- **It stores links, not videos.** Reels stay on Instagram with their creators. Stash keeps the link, caption,
  creator and your own notes.
- **It replies inside Instagram's rules.** Bots may only message someone within 24 hours of their last message, so
  later reminders go by phone notification or email instead.
- **It's invite-only by default.** You decide who joins.

## Run your own copy

### What you need

- An Instagram account to be "your Stash" (a professional account, free to switch).
- A Meta developer app (free) connected to that account.
- A server that's always on: Oracle Cloud's Always Free VM works (free), or any Linux server with Docker.
- About two hours, mostly waiting on sign-ups.
- Optional: an email provider's free plan (Brevo or Resend) for email reminders and waitlist emails.

**Cost at small scale:** nothing. The free server comfortably serves a private group of dozens to a few hundred
people.

### Get the code

The repository is private: ask its owner for access. It has no open-source license yet, so check with the owner
before you copy or redistribute it.

### Follow the guide

Open **[go-live.html](go-live.html)** in a browser (or read [GO_LIVE.md](../GO_LIVE.md)). It walks through every
step:
1. the Instagram account
2. the Meta app
3. the server
4. connecting the webhook
5. a first real test
6. monitoring
7. email
8. the legal pages
9. inviting your first members

Tick-boxes remember your progress, and every command fills in your own address.

Opening it to people beyond the testers listed on your Meta app needs Meta's **App Review**.
[APP_REVIEW.md](APP_REVIEW.md) has the full kit for that.

## Make it fit your use case

Most changes are one setting, or one small file.

| You want | Change |
|---|---|
| Your own Instagram handle | `IG_USERNAME` in `deploy/.env` and `WAITLIST_IG_USERNAME` in `deploy/waitlist.env` |
| Your own shelves (e.g. "Drills", "Plays", "Nutrition" for a sports club) | Edit `app/categories.py`: shelf names in order, and the words that sort a reel onto each. `ALIASES` lets people type `shelf food` |
| Your community's time zone | `DEFAULT_TIMEZONE` (members' own devices take over once they open the app) |
| Your name on the legal pages | `OPERATOR_NAME` and `CONTACT_EMAIL`; then read `/privacy` and `/terms`, and have a lawyer review them |
| Your own words on the home page | `waitlist/waitlist_service/page.py`: headline, steps, colours. It deploys on its own without touching the product |
| Bot replies in your tone or language | The reply texts in `app/bot.py` (help, invite-only, handoff) and `app/worker.py` ("Saved to …") |
| Let a whole group join with one link | Create an invite with **Uses** set to the group size on the admin page |
| Keep or drop waitlist emails sooner | `WAITLIST_FORGET_AFTER_DAYS` (default 90 after the invite) |
| Your own domain instead of sslip.io | Point the domain's DNS A record at the server, then set `STASH_DOMAIN` and `PUBLIC_BASE_URL` |
| Alerts in Discord or Slack instead of ntfy | Put that webhook URL in `ALERT_WEBHOOK_URL` |

**Use cases this fits well:**
- **Friends or a family** saving recipes, trips and gift ideas.
- **A fitness or sports club** collecting drills and routines on shared shelves.
- **A creator's community** collecting inspiration.
- **A study group** saving explainer reels.
- **A small team** keeping references.

Each member's stash is private to them. Shared piles aren't built yet.

**After changing code:** run the tests (`pytest`, plus `cd waitlist && pytest`, plus the browser tests in
`frontend/`), merge to `main`, then on the server run `sh deploy/deploy.sh`. It rebuilds only what changed.

## Running it day to day

| What | How |
|---|---|
| Invite people | Admin page → **Create invite**, or **Invite** from the home-page waitlist |
| Answer a person who sent `human` | Reply in your account's Instagram inbox within 24 hours (your phone gets an alert) |
| Know it's healthy | Phone alerts (ntfy), uptime checks (UptimeRobot) and backup checks (healthchecks.io) tell you when something's wrong. The admin **Health** card shows details |
| Update | `sh deploy/deploy.sh` on the server |
| Backups | Automatic every night, kept 14 days. Copy them off the server now and then, and rehearse a restore monthly (the go-live page has the commands) |
| Privacy requests | Most members self-serve from **Account**. Answer emails within 30 days |
| Instagram token | Renews itself weekly. Replace it only if it's revoked (the admin page and an alert will tell you) |

## Questions

**Does Stash see my Instagram account or my Saved list?** No. It only sees messages people choose to send to the
Stash account.

**What happens if Instagram changes its API?** Stash uses only Meta's official APIs, and is built to fail safely
and alert the operator. Importing from Instagram's data download works independently as a second path.

**Is my data safe?**
- Everything travels over HTTPS.
- Sign-in tokens are stored only as hashes.
- The waitlist is kept in a separate database.
- Old message records are deleted automatically.
- You can download or delete everything yourself.

**How many people can one copy handle?** Comfortably dozens to a few hundred on the free server. TECHNICAL.md
section 10 explains what changes beyond that.

**Does it work with TikTok or YouTube?** Not yet. Instagram only, for now.

**Who do I ask?** The operator of the copy you use, at the contact on its `/privacy` page. For the code, the
repository's owner.
