# Going live

**Prefer a checklist?** Open [docs/go-live.html](docs/go-live.html) in a browser: the same steps and more, with tick-boxes that remember your progress and commands filled in with your own address.

This takes Stash from your laptop to a real server, connected to a real Instagram account. You'll need about an hour, mostly waiting on sign-ups. Each step says where to click and what to copy.

**What it costs:** nothing, on Oracle Cloud's Always Free server. Email reminders are free on Brevo or Resend's free plans.

**Why Oracle and not Vercel:** Vercel runs short-lived functions. Stash needs one program that is always on: it keeps the database on a disk and sends reminders on time. Oracle's free server is exactly that, so nothing in Stash has to change.

**Never paste a secret into a chat, an issue or a commit.** Secrets go only in `deploy/.env` on the server.

---

## 1. The Instagram account

1. Pick the handle people will message, e.g. `@stash` (if it's taken: `@stash.saves`, `@getstash`…). Create it, or use an account you have.
2. In the Instagram app: **Settings → Account type and tools → Switch to professional account**. Choose **Business** or **Creator**. Either works.
3. Turn on access for apps: **Settings → Messages and story replies → Message controls → Connected tools → Allow access to messages**. Without this, Instagram never tells Stash about DMs.

## 2. The Meta app (first half)

1. Go to [developers.facebook.com](https://developers.facebook.com) and log in with the Facebook account that will own the app. Accept the developer terms if asked.
2. **My Apps → Create app**. For the use case pick **Manage messaging & content on Instagram**, then follow the steps to create it.
3. Open the app's **API setup with Instagram login** page. Copy the **Instagram app secret** shown there. This is `IG_APP_SECRET`. The server needs it before it will start, which is why this comes before step 3.
4. Leave this tab open. You'll come back for the webhook and the token once the server is online.

## 3. The server (Oracle Cloud, free)

**Create it**

1. Sign up at [oracle.com/cloud/free](https://www.oracle.com/cloud/free/). They ask for a card to check you're a person. Always Free resources aren't charged. Pick a home region near your users (e.g. India West (Mumbai) or India South (Hyderabad)). It can't be changed later.
2. **Compute → Instances → Create instance**:
   - Image: **Canonical Ubuntu 24.04**.
   - Shape: **Ampere → VM.Standard.A1.Flex**, 1 OCPU and 6 GB memory is plenty. If it says out of capacity, try again later or pick **VM.Standard.E2.1.Micro** (also free).
   - SSH keys: **Generate a key pair for me** and download the private key, or paste your own public key.
   - Create it, then copy its **Public IP address**.
3. Open the web ports in Oracle's network: on the instance page click the **subnet** → its **Security list** → **Add ingress rules** → source `0.0.0.0/0`, TCP, destination port `80`. Add a second rule for `443`.

**Your address.** No domain yet? Use the IP with dashes plus `.sslip.io`. For IP `140.238.1.2` that's `140-238-1-2.sslip.io`. It works with HTTPS straight away. You can switch to your own domain any time: point its DNS A record to the IP and change the two lines in `deploy/.env`.

**Set it up.** On your computer:

```bash
ssh -i path/to/your-private-key ubuntu@YOUR_PUBLIC_IP
```

Then on the server. The repository is private, so give the server a read-only key for it:

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 && cat ~/.ssh/id_ed25519.pub
```

On GitHub open the repo **Settings → Deploy keys → Add deploy key**. Paste that line and leave "Allow write access" off. Then:

```bash
git clone git@github.com:Maherimtiyaz/stash.git ~/stash && cd ~/stash && sh deploy/server-setup.sh
```

Log out (`exit`) and SSH in again, so Docker works without `sudo`. Then:

Make the three settings files from their examples, and generate every password and key at once. The generator runs in a throwaway container, so nothing needs installing:

```bash
cd ~/stash && for f in postgres waitlist; do cp deploy/$f.env.example deploy/$f.env; done && cp deploy/.env.production.example deploy/.env
```

```bash
docker run --rm -v "$PWD/scripts:/s:ro" python:3.13-slim sh -c "pip install -q cryptography && python /s/make_secrets.py"
```

It prints three groups, one per file. Keep the output open, and save it in your password manager: it's the only copy.

1. **`nano deploy/postgres.env`**: paste the three lines under `---- deploy/postgres.env`. These are the database passwords: one for Postgres itself, one for the product and one for the waitlist.
2. **`nano deploy/.env`** (the product):
   - Paste the lines under `---- deploy/.env`: `DATABASE_URL`, `SECRET_KEY`, `ADMIN_TOKEN` (your admin login), `IG_VERIFY_TOKEN`, `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY` and `APP_ENV`.
   - `STASH_DOMAIN`: your address, e.g. `140-238-1-2.sslip.io`.
   - `PUBLIC_BASE_URL`: the same address with `https://` in front.
   - `VAPID_SUBJECT`: `mailto:` plus your email. Push services contact it if something goes wrong.
   - `IG_APP_SECRET`: from step 2.
   - `IG_USERNAME`: your handle without the @.
   - `OPERATOR_NAME`: your name or your company's. It's shown on the privacy policy and terms as who runs Stash.
   - `CONTACT_EMAIL`: where people send privacy and deletion requests. Use an inbox you read: you've promised a reply within 30 days.
   - `IG_ACCESS_TOKEN`: leave it empty for now.
3. **`nano deploy/waitlist.env`** (the waitlist; every name starts with `WAITLIST_`):
   - Paste `WAITLIST_DATABASE_URL` and `WAITLIST_ADMIN_TOKEN` from the waitlist group. The admin token is your login for the waitlist admin page, separate from the product's.
   - `WAITLIST_PUBLIC_URL`: the same `https://` address.
   - `WAITLIST_CORE_ADMIN_TOKEN`: the product's `ADMIN_TOKEN`, so **Invite** can ask the product for invite links.
   - `WAITLIST_IG_USERNAME`: the same handle as `IG_USERNAME`.

In nano, save with Ctrl+O, Enter, then exit with Ctrl+X.

**The databases.** One PostgreSQL server holds two separate databases: `stash` for the product and `stash_waitlist` for the waitlist. Each has its own login, so neither service can read the other's data. They're created on the first start, and each service sets up its own tables.

Start everything:

```bash
sh deploy/deploy.sh
```

The first build takes a few minutes. Then open `https://YOUR_ADDRESS/healthz` in a browser. It should show `{"ok":true,"dry_run":true}` with a padlock. `dry_run` means replies are only logged until step 4 adds the token.

`https://YOUR_ADDRESS/` should show the home page with the waitlist form. That's the link to put in your X and LinkedIn posts: its share image shows up in the link preview.

If something doesn't load, run `docker compose -f deploy/docker-compose.yml logs --tail 50`. A "refusing to start in production" message lists exactly which value to fix, in `deploy/.env` (product) or `deploy/waitlist.env` (waitlist). A "password authentication failed" message means a password in a `DATABASE_URL` doesn't match `deploy/postgres.env`.

**Nightly backups** of both databases (the product's and the waitlist's), as separate dump files, kept for 14 days:

```bash
(crontab -l 2>/dev/null; echo "17 3 * * * $HOME/stash/deploy/backup.sh >> $HOME/stash-backup.log 2>&1") | crontab -
```

The `backup.sh` script runs `docker compose` from `deploy/`, so it picks up the right compose file by itself. Backups land in `~/stash-backups`. To restore one, the command is at the top of `deploy/backup.sh`. Copy that folder off the server now and then, because a backup on the same machine won't survive losing the machine.

## 4. The Meta app (second half)

Back on the app's **API setup with Instagram login** page:

1. **Generate access tokens**: add your Instagram account and log in to it. Copy the token. This is `IG_ACCESS_TOKEN`.
2. **Configure webhooks**:
   - Callback URL: `https://YOUR_ADDRESS/webhooks/instagram`
   - Verify token: your `IG_VERIFY_TOKEN` from `deploy/.env`
   - Click **Verify and save**, then subscribe to the **messages** field.
3. On the server, put the token in `deploy/.env` (`IG_ACCESS_TOKEN=…`) and restart the product:

```bash
cd ~/stash && sh deploy/deploy.sh product
```

`/healthz` now shows `"dry_run":false`.

**Privacy and deletion links.** In the Meta app's **Settings → Basic** (and in the Instagram API setup, where it asks), fill in:

- Privacy policy URL: `https://YOUR_ADDRESS/privacy`
- Terms of service URL: `https://YOUR_ADDRESS/terms`
- User data deletion: choose **Data deletion instructions URL**, and use `https://YOUR_ADDRESS/data-deletion`

Meta needs these before the app can go **Live**. Read both pages once with your own details in place. They describe exactly what the code does, but they're not legal advice: have a lawyer look at them before a public launch.

**Who can use it.** Stash only messages people who DM your own account. Meta treats that as an app for your own business. Check the app's **App Review** page for which access level it needs. While the app is in **development mode**, only people with a role on the app (Admin, Developer or Tester, under **App roles**) can reach it. That's a fine way to run the first private beta with friends. Before opening invites to strangers, switch the app to **Live** and request whatever access App Review lists for `instagram_business_manage_messages`. **[docs/APP_REVIEW.md](docs/APP_REVIEW.md)** has the whole kit: the checklist, reviewer instructions, a screencast script, text for each permission and the app icon.

**The token renews itself.** An Instagram token lasts 60 days. Stash swaps it for a fresh one every week, so it stays at least 53 days from expiry. The admin page's **Instagram token** card shows how many days are left and when it was last refreshed. If a refresh fails, Stash retries every hour, shows the error on that card, and writes a loud warning to the log once fewer than 10 days are left. The token only needs replacing by hand if it's revoked: for example, if you change the Instagram password or remove the app. In that case, generate a new one on the same page, put it in `deploy/.env` and restart. Stash notices the new value and uses it from then on.

## 5. First real test

1. Open `https://YOUR_ADDRESS/admin` and sign in with your `ADMIN_TOKEN`. Create an invite.
2. Open the invite link on your phone, enter your name, and DM the `STASH-XXXXXX` code to your Instagram account from your personal account.
3. Share any reel to the account. You should get "Saved to …" back within a few seconds, and see it in the web app.
4. Watch it happen: `docker compose -f deploy/docker-compose.yml logs -f stash`.

If the reel saves but its title or link is missing, the shape of Instagram's message differs from what `app/instagram.py` expects. Copy one log line of the webhook body (it contains no secrets) and it can be fixed in minutes. If nothing arrives at all, check step 1.3 (Connected tools) and the **messages** subscription.

Then, on your phone:

- Open the **Reminders** panel (the bell) and turn on notifications. On iPhone, first add Stash to the home screen.
- Press **Send me a test**.
- Import your own Instagram export (**Import from Instagram**).

## 6. Monitoring (15 minutes, free)

Three alarms, so you hear about problems before members do.

**1. Is it up?** Sign up at [UptimeRobot](https://uptimerobot.com) (free, checks every 5 minutes) and add two **HTTP(s)** monitors:

- `https://YOUR_ADDRESS/healthz`, the product.
- `https://YOUR_ADDRESS/waitlist/healthz`, the waitlist.

Each answers **200** when all is well. It answers **503** when something a member would notice is wrong:

- the database is down
- replies to Instagram are stuck for 15 minutes
- reminders are 15 minutes late
- the background worker has stalled
- the Instagram token is under 10 days from expiring

The answer names the check that failed. UptimeRobot also alerts if the server stops answering at all. Set it to notify you by email or through its app.

**2. Did something break?** Errors inside Stash are sent to your phone, at most once per 30 minutes for the same problem. Emails, Instagram IDs and tokens are removed first. The easiest channel is ntfy (free, no account):

1. Install the **ntfy** app on your phone. Subscribe to a long random topic, e.g. `stash-alerts-7f3k9q2x`. Anyone who guesses the topic can read it, so make it long.
2. In `deploy/.env` set `ALERT_WEBHOOK_URL=https://ntfy.sh/stash-alerts-7f3k9q2x`. In `deploy/waitlist.env`, set `WAITLIST_ALERT_WEBHOOK_URL` to the same value.
3. Run `sh deploy/deploy.sh all`, open the admin page, and press **Send a test alert** on the **Health** card. Your phone should buzz.

A Discord or Slack webhook URL works the same way. `ALERT_EMAIL` adds email, once email is set up. Every five minutes the server also runs the same checks as `/healthz` and alerts you on any that fail.

**3. Did last night's backup run?** At [healthchecks.io](https://healthchecks.io) (free), create a check with period **1 day** and grace **2 hours**. Put its ping URL in `deploy/.env` as `BACKUP_PING_URL`. The nightly backup pings it when it succeeds, and pings `/fail` when it doesn't. If no ping arrives, healthchecks.io emails you.

## 7. Email reminders (optional)

Create a free account at [Brevo](https://www.brevo.com) or [Resend](https://resend.com), verify a sender address or domain, and copy its SMTP settings into `deploy/.env`:

- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USER`
- `SMTP_PASSWORD`
- `MAIL_FROM`

Restart with `sh deploy/deploy.sh product`. Then **Send me a test** in the app. The waitlist's emails use their own `WAITLIST_SMTP_*` settings in `deploy/waitlist.env`, which can be the same provider. Restart it with `sh deploy/deploy.sh waitlist`.

## Updating later

```bash
cd ~/stash && sh deploy/deploy.sh
```

It pulls the latest `main` and rebuilds only what changed since the last deploy:

- A change in `waitlist/` rebuilds the waitlist only, and the product keeps running untouched.
- A product change rebuilds the product only.
- Docs, tests and CI changes rebuild nothing.
- A change to the routes in `deploy/Caddyfile` reloads Caddy.

To force one service, run `sh deploy/deploy.sh waitlist`, `product` or `all`. After editing `deploy/.env` or `deploy/waitlist.env`, run `sh deploy/deploy.sh product` or `waitlist` to restart that service with the new settings. Use `all` after changing `deploy/docker-compose.yml` itself.

The databases live on a Docker volume, so updates and restarts keep everyone's saves and the waitlist. Schema changes are applied automatically when a service starts.
