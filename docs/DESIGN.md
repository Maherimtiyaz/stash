# Stash: design document

Why Stash exists, what it does and doesn't try to do, the decisions that shaped it, with the alternatives we turned
down and why, and how it looks and feels. How it's built is in [TECHNICAL.md](TECHNICAL.md).

---

## 1. The problem

People save Instagram reels all the time: a recipe for the weekend, a café in Goa, a workout, a coding tip.
Instagram's **Saved** folder is where they go to die:

- **No search.** You scroll a grid of thumbnails, trying to remember what one looked like.
- **No structure by default.** Collections exist, but sorting into them takes taps at the moment of saving, so
  almost nobody keeps it up.
- **No memory.** A reel saved "for Saturday" never comes back on Saturday.
- **No way out.** Instagram offers no API for a person's Saved list, so no tool can simply read it.

People end up with hundreds or thousands of saves they never open again. The intent was real; the follow-through
had no help.

## 2. Goals and non-goals

**Goals**

1. **Saving takes the same effort as sharing with a friend:** paper plane → @stash. No new app to open first.
2. **Every save is findable later** by a word, a place, a creator or a shelf, in under a second.
3. **Saves come back when they're useful:** reminders, a week plan, and a capsule that resurfaces forgotten ones.
4. **Old saves come along:** a person's existing Saved list can be brought in.
5. **Private and trustworthy:** minimal data, easy export, real deletion, and a policy that matches the code.
6. **Runs for ₹0 at private-beta scale,** operated by one person.

**Non-goals (for now)**

- Reading anyone's Instagram account, feed or Saved list directly. There's no sanctioned way, and scraping would
  break Instagram's terms and risk the account.
- Storing videos. Stash keeps links, captions and the person's own notes. The content stays with its creators on
  Instagram.
- Social features: sharing piles, following people, public profiles.
- A native mobile app. An installable web app covers it at this stage.
- Platforms other than Instagram.

## 3. Who it's for

**The saver:** 18–35, on Instagram daily, with hundreds to thousands of saves across food, travel, fitness, tech
and style. They plan loosely ("this weekend", "next trip") and forget specifics. They'll share a reel to a friend
without thinking, but won't open a separate app to file it.

**Jobs to be done:**
- "When I see something I want to try, help me keep it without breaking my scroll."
- "When I'm deciding what to cook or where to go, help me find the thing I saved."
- "When the day I planned comes, remind me."

**The operator:** one person running a private beta on a free server, who needs to know when something breaks
without watching dashboards.

## 4. Requirements

| Area | Requirement | Where it's met |
|---|---|---|
| Saving | Share a reel to @stash → filed and confirmed in seconds | Webhook + worker, "Saved to Travel ✓" reply |
| Organising | Shelves automatically; piles, plans and notes by the person | Keyword shelves; DM commands; web app |
| Finding | Search by words, filters, shelf; works on a phone | Search view with `/` commands |
| Remembering | Reminders that reach the person even outside Instagram's 24 h window | DM → push → email cascade |
| Old saves | Import Instagram's data download, collections included | Importer with undo |
| Access | Invite-only beta; prove which Instagram account is yours | Invite → link code DMed to @stash |
| Privacy | Export, delete, minimal retention, policy matches code | Account panel, DM deletion, retention jobs, tests |
| Reliability | Operator hears about failures first | Health checks, alerts, backup pings |
| Cost | ₹0 at beta scale | One Oracle Always Free VM, free monitoring tiers |
| Meta rules | Reply only within 24 h of the person's message; offer a human | Outbox respects the window; `human` handoff |

## 5. Key decisions

Each decision lists what we chose, what we turned down, and the trade-off we accepted.

### D1. The DM is the save button

- **Chose:** people share reels to an Instagram business account by DM, using the official Instagram Messaging
  API. Their history comes in through Instagram's own data download.
- **Turned down:**
  - Scraping the Saved list with the person's password. This breaks Instagram's terms, endangers their account,
    and means holding credentials.
  - A browser extension. It doesn't work in the Instagram mobile app, where saving happens.
  - Asking people to paste links into a separate app. That's too much friction at the moment of saving.
- **Trade-off:** Stash only sees what people actively send. That's also a privacy feature: Stash never sees
  anything else.

### D2. Invite-only, with a code that proves your Instagram

- **Chose:** an invite link creates the account, and the person then DMs a one-time code (`STASH-ABC123`, valid 30
  minutes) to @stash. The message arrives from their Instagram ID, which links the two.
- **Turned down:** "Log in with Instagram". It needs extra Meta permissions and review, and still wouldn't reveal
  which chat ID belongs to whom.
- **Trade-off:** one extra step at signup, but the link is exact and needs no password.

### D3. Sign-in links, not passwords

- **Chose:** Stash sends single-use sign-in links (24 h) in the chat. The web app swaps one for a 30-day session.
  Only hashes are stored.
- **Why:** no passwords to leak or reset. The Instagram chat is already an authenticated channel to the person.

### D4. Answer Meta fast; do the work in a queue

- **Chose:** the webhook verifies, dedupes and records, then returns. A worker sorts saves, sends due reminders and
  flushes an **outbox** of replies, with retries.
- **Why:** Meta retries slow or failed webhooks, and the Send API can fail transiently. Idempotency by message ID,
  plus an outbox, means nothing is lost or doubled.

### D5. A boring monolith on one always-on server

- **Chose:** one FastAPI process with the worker as a thread, React built into static files, Docker Compose, and
  Caddy for HTTPS, on a free Oracle VM.
- **Turned down:**
  - **Serverless (Vercel):** no always-on worker, no local database.
  - **Microservices:** too much operating for one person.
  - **Managed platforms:** they cost money from day one.
- **Trade-off:** one machine is one point of failure. Mitigated with nightly backups, monitoring, and a documented
  restore drill. The scaling path is written down (TECHNICAL.md section 10).

### D6. PostgreSQL (moved from SQLite)

- **Chose:** Postgres 16, with versioned SQL migrations and a connection pool.
- **History:** Stash started on SQLite for speed of building, and moved to Postgres before launch.
- **Why:** concurrent access from the web and the worker, real migrations, standard backups (`pg_dump`), and room
  to grow.
- **Detail:** writes take one lock, so they still run one at a time. This kept the code's check-then-write logic
  exactly as safe as before, with a test proving the race is closed. Moving to row locks is the next step if
  traffic needs it.

### D7. The waitlist is a separate service

- **Chose:** the public home page and email waitlist run as their own service, with their own code, settings,
  database and role, Docker image, tests and CI. They talk to the product only through its admin API, to create
  invites.
- **Why:**
  - The waitlist faces the public internet and changes with marketing; the product changes with features. Keeping
    them apart means a home-page tweak can't break saving, and doesn't redeploy the product.
  - The waitlist's data has its own lifecycle: emails are deleted 90 days after the invite.
- **Trade-off:** a few lines of duplication, such as the alert sender, in exchange for isolation that tests
  enforce.

### D8. Shelves by simple rules first

- **Chose:** keyword rules on the caption and creator (`app/categories.py`). Shelves the person picks always win.
  Imports guess from collection names.
- **Turned down for now:** an AI classifier on every save. It's better quality, but it costs per save, sends
  captions to a third party, and needs a privacy-policy update.
- **Trade-off:** some saves land in **Unsorted**, which is easy to fix by hand, and the AI step has a ready place
  (`understand()` in the worker).

### D9. Reminders that respect Instagram's 24-hour rule

- **Chose:** try a DM first, only if the person messaged in the last 24 hours (with an hour of margin), then Web
  Push to their devices, then email.
- **Why:** Meta forbids bot messages outside that window. A reminder that silently fails is worse than none.

### D10. Time follows the person

The web app sends the device's time zone with every request, and the server remembers it for DMs. "Saturday", "on
this day" and "remind tomorrow" mean the person's own clock, even when travelling. Reminders are stored as exact
UTC moments.

### D11. Privacy by design, tested

- **Minimal data:** collect only what each feature needs. Store link and session tokens as hashes.
- **Retention:** delete message IDs, sent replies and handoff notes after 30 days, and waitlist emails 90 days
  after the invite.
- **Exit:** export everything in one file, and delete everything three ways (app, DM, email).
- **Honesty:** every number on `/privacy` is checked against the code by a test. Alerts strip emails, IDs and
  tokens before they leave the server.

### D12. Hear about problems before members do

- **Chose:** free tools. UptimeRobot polls `/healthz`, which really checks the database, stuck replies, late
  reminders, a stalled worker and the Instagram token. ntfy pushes error alerts to the operator's phone, throttled.
  healthchecks.io watches the nightly backup.
- **Turned down:** a full observability stack. It's too heavy for one person at beta scale.

### D13. A person is always reachable

`human` hands the chat to the operator, and the bot stays quiet there for 12 hours. Meta requires an escalation
path, and it's simply right for a product that talks to people.

## 6. Product and experience design

### 6.1 The two surfaces

**Instagram chat.** This is where saving happens, so it must be instant and quiet:
- **One confirmation per reel:** "Saved to Travel ✓", plus what changed ("pile Goa trip · reminder Sat 19:00").
- **Plain words as commands:** `#goa-trip`, `remind sat 7pm`, `plan tue`, `done`, `note: …`, `find pasta`. They
  can go in the same message or right after, and apply to the latest save.
- **Mistakes get guidance, not guesses:** an unreadable time gets examples back, never a wrong reminder.

**The web app.** This is where finding and planning happen. It opens on **Search**, because finding is the reason
people come back. The other tabs are **Capsule** (rediscover), **Piles** (stacks, with a moodboard inside) and
**Plan** (the week, drag and drop). Panels for Reminders, Import and Account open over any tab. Every save opens
in a Viewer with its note, pile, plan and "Nudge me".

### 6.2 Look and feel

**Inside the app: "sticker book".** Peach paper with a dot grid, ink outlines, hard offset shadows, and reels as
bold 9:16 cards tilted slightly like stickers. Small tactile motion on every press. Type is Unbounded for display,
DM Sans for text and Caveat for hand-written notes. A full dark theme is included.

**Public face: "Stash after dark".** The home page, legal pages, launch film and go-live guide share one brand:
- **Ground and type:** a deep ink ground with cream type and generous space.
- **Mark:** the tangerine ✦ twinkle star is the one hero mark, in the wordmark `stash✦`.
- **Accents:** hand-drawn sun-yellow strokes for emphasis, and the shelf colours (sun, pink, mint, cobalt) as the
  only other colour.

**Brand basics:**

| Element | Value |
|---|---|
| Wordmark | `stash✦`: lowercase, Unbounded 900, the star in tangerine |
| Tangerine | `#ff5a1f` (the star, primary actions) |
| Sun | `#ffc83d` (highlights, underlines) |
| Ink | `#1a1014` / `#161011` (after dark) |
| Paper / cream | `#fff1e6` |
| Shelf colours | Mint `#19c37d`, Cobalt `#3d5afe`, Pink `#ff6fb5` |
| Voice | Short, plain, warm. "Saved to Travel ✓", not "Your content has been successfully categorised." |

### 6.3 Accessibility

What's in place today:
- **Keyboard:** works throughout, including Capsule's arrow keys and Escape to close panels.
- **Touch:** the main round buttons are 44 px.
- **Motion:** animations stop under "reduce motion".
- **Phones:** layouts are tested at phone width by the browser tests.
- **Screen readers:** icon buttons have labels, and status changes (toasts, test results, imports) are announced.

A full audit, including contrast in both themes and screen readers end to end, is still to do before a public
launch.

### 6.4 The launch

A 25-second pre-launch film in the after-dark brand, with this story:

1. Saved for later.
2. Lost among 1,247 saves.
3. The star sorts them onto shelves.
4. "goa sunset" finds the reel.
5. `stash✦`: "Your saves, finally findable."

The home page carries the same story, with the waitlist form, and its share image is used on X and LinkedIn.

## 7. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Meta changes or restricts the Messaging API | Saving stops | Official APIs only; tolerant webhook parser; import as a second path; alerts on failures |
| App Review rejected or delayed | Can't open to strangers | The beta runs with Instagram Testers; `docs/APP_REVIEW.md` kit; human handoff in place |
| Token revoked (password change) | Replies stop | Health check and alert; admin card; documented fix |
| Free VM reclaimed or fails | Outage, possible data loss | Pay-as-you-go upgrade to avoid idle reclamation; nightly off-site-able backups; restore drill; uptime alerts |
| Spam or abuse | Load, noise | Invite-only; rate limits; strangers' reels aren't stored |
| Wrong shelves | Mild annoyance | Person's choice wins; Unsorted shelf; AI step planned |
| Legal gaps | Compliance risk | Policy generated from real behaviour; lawyer review before a public launch |

## 8. How to judge the beta

Nothing tracks people's behaviour beyond what the product needs. These can be counted from the database with SQL,
without adding analytics:

| Signal | Question | Measure |
|---|---|---|
| Activation | Do invited people link Instagram? | Accounts with `ig_accounts` / redeemed invites |
| Habit | Do they keep sending reels? | Saves per member per week, weeks 1–4 |
| Value | Do they come back to find things? | Sessions per week; saves marked tried |
| Follow-through | Do reminders lead to action? | Reminded saves later marked done |
| Fit | Do imports stick? | Members who import vs those who don't, still saving at week 4 |

## 9. Open questions and next steps

1. **Smarter shelves:** an AI step on the caption and creator. Needs a provider choice, a cost ceiling and a
   privacy-policy line.
2. **Thumbnails:** Meta oEmbed, after App Review.
3. **Sharing a pile** with a friend: the most-requested social feature in similar tools. Keep it optional and
   private by default.
4. **A second platform** (YouTube Shorts, TikTok links pasted into the DM) once Instagram is solid.
5. **Scale:** row locks, a separate worker, full-text search, when the beta outgrows one VM (TECHNICAL.md
   section 10).
