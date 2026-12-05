# Meta App Review kit

Everything for asking Meta to let Stash message people beyond the testers on your app: what to check before you
submit, what the reviewer needs, the screencast to record, and text to paste into each box.

**When you need it.** While the Meta app is in development mode, only people with a role on it (Admin, Developer or
Tester) can message @stash and get answers. That's enough for a private beta of friends: add them as **Instagram
Testers** under **App roles**. For anyone else, switch the app to **Live**, and request the access that the app's
**App Review** page lists for the permissions below. Meta changes these screens often. If a box here doesn't match
what you see, follow Meta's wording and adapt the text.

**What Meta may also ask for: Business Verification.** If the review page asks for *Advanced Access*, Meta also
needs your business verified (**Business Settings → Security Center**). That needs official documents for a
business, such as a registration certificate or a utility bill in the business's name, and can take days. Start it
early if it's asked for.

---

## 1. Before you submit

- [ ] Stash is live on HTTPS, and `https://YOUR_ADDRESS/healthz` answers 200.
- [ ] `OPERATOR_NAME` and `CONTACT_EMAIL` are set, and `/privacy`, `/terms` and `/data-deletion` show your details.
- [ ] **Settings → Basic** in the Meta app has:
  - **App icon:** `docs/app-icon-1024.png` (1024×1024)
  - **Privacy policy URL:** `https://YOUR_ADDRESS/privacy`
  - **Terms of service URL:** `https://YOUR_ADDRESS/terms`
  - **User data deletion:** *Data deletion instructions URL*, set to `https://YOUR_ADDRESS/data-deletion`
  - **Category:** *Lifestyle* (or *Productivity*)
  - **Contact email:** the same inbox as `CONTACT_EMAIL`
- [ ] Webhooks are subscribed to **messages**, and a real reel to @stash gets "Saved to …" back.
- [ ] `ALERT_WEBHOOK_URL` is set, so you'll see the reviewer's **human** request (section 4) and answer it fast.
- [ ] A **reviewer invite** exists. On the admin page, create one with **Uses: 5**, **Expires in: 30** days and
      **Who is it for: Meta App Review**. Its link goes in the reviewer instructions below.
- [ ] The screencast is recorded (section 3).

## 2. Reviewer instructions

Paste this into the **App Review** notes, or into "How can reviewers test your app?". Replace the two placeholders
first.

```text
Stash is a personal tool for saving and finding Instagram reels. A person shares a reel to our Instagram
business account @YOUR_HANDLE in a DM; Stash replies to confirm it was filed, and the reel appears,
sorted and searchable, in our web app. Stash only messages people who have messaged @YOUR_HANDLE first,
and only within Instagram's 24-hour window.

Stash is invite-only. To test:
1. Open this invite link and enter any name: INVITE_LINK
2. The next page shows a code like STASH-ABC123. From any Instagram account, send that code in a DM
   to @YOUR_HANDLE. Stash replies "You're in" with a link to the web app.
3. Share any reel to @YOUR_HANDLE (paper-plane button > @YOUR_HANDLE). Stash replies "Saved to <shelf>".
4. Optional: in the same chat send "#trip remind sat 7pm" (puts it on a pile and sets a reminder),
   "find <a word from the reel>" (search), or "help" (all commands).
5. Open the link Stash sent (or send LIBRARY for a new one) to see the reel in the web app.
6. To reach a person, send "human". The bot replies, stays quiet in that chat, and we answer from
   the Instagram inbox.
7. To delete everything, send "delete my account", then "DELETE MY STASH". The same is in the web app
   under Account. Data deletion instructions: https://YOUR_ADDRESS/data-deletion

instagram_business_basic is used to identify our own business account and receive its webhooks.
instagram_business_manage_messages is used to receive the messages people send to our account and to
reply to them. We do not read any other account's messages or content.
```

## 3. Screencast script (about 3 minutes)

Record at 1080p or higher, in English. Add captions (or text on screen) saying what each step shows. Use a test
Instagram account that isn't your own personal one. Meta wants to see each permission being used in the real
product. Show the phone with screen mirroring next to the browser, or record them one after the other.

| # | Show | Caption |
|---|---|---|
| 1 | The Meta app dashboard → **Instagram** → **API setup with Instagram login** → **Generate token**. Log in as the @stash business account, and show Instagram's permission screen listing *basic* and *manage messages* access. Approve. | "Our own business account grants Stash access to its messages (instagram_business_basic, instagram_business_manage_messages)." |
| 2 | The Stash admin page → create an invite → copy the link. | "Stash is invite-only. We create an invite." |
| 3 | On the phone, logged in as the **test** Instagram account: open the invite link, enter a name, see the `STASH-…` code. | "A new member accepts the invite and gets a one-time code." |
| 4 | In Instagram, DM the code to @stash. Stash replies "You're in…". | "The member messages our account. We receive it by webhook (manage_messages) and reply with the Send API." |
| 5 | Share a reel to @stash. A few seconds later: "Saved to Travel ✓". | "Sharing a reel saves it. Stash replies only because the member messaged first." |
| 6 | Send `#goa-trip remind sat 7pm`. Show the reply. | "Commands in the chat file it on a pile and set a reminder." |
| 7 | Tap the app link. Show the reel on its shelf in the web app, and search for it. | "The reel in the member's library, sorted and searchable." |
| 8 | Send `human`. Show the bot's reply. Then reply as a person from the @stash inbox in the Instagram app. | "Human escalation: the member can always reach a person." |
| 9 | Send `delete my account`, then `DELETE MY STASH`. Show the reply, then the web app signed out. Briefly show `/data-deletion` and `/privacy`. | "Members can delete all their data from the chat or the app." |

Keep it calm and readable. Pause a second on each reply, and don't speed the video up.

## 4. Text for each permission

Meta asks "How will your app use this permission?" for each one. Paste and adjust.

**instagram_business_basic**

```text
Stash uses instagram_business_basic only for our own Instagram professional account (@YOUR_HANDLE): to
identify the account that receives messages and to subscribe it to messaging webhooks. We don't access
any other account's profile or media. The screencast (step 1) shows our account granting access.
```

**instagram_business_manage_messages**

```text
People share Instagram reels and posts with our account @YOUR_HANDLE in a DM to save them. Stash
receives each message by webhook, files the shared reel in that person's private library (a reel link,
its caption and the creator's name), and replies once to confirm ("Saved to Travel ✓"). Replies also
answer commands the person types (for example "find pasta" or "help"), and send a reminder they asked
for, always inside Instagram's 24-hour window after their last message. We never message anyone who
hasn't messaged us, never send marketing, and never read conversations outside our own account's inbox.
A person can type "human" at any time to reach a member of our team, who replies from the Instagram
inbox. The screencast shows each of these (steps 4 to 9).
```

**Human Agent** (Meta may add it on its own when you request messaging)

```text
When a person types "human", the bot stops replying in that chat and alerts our team, who answer from
the Instagram inbox. The Human Agent tag lets us finish that conversation within 7 days if the person
messaged outside business hours.
```

If you don't want to answer later than 24 hours, leave Human Agent out where the form makes it optional.

## 5. Data handling questions

Meta's **Data handling** (or **Data Use Checkup**) section asks who handles the data and how. Answers that match
the privacy policy:

- **Who processes the data?** You, the operator, plus:
  - your hosting provider (the server and its database)
  - your email provider, if email is turned on
  - an alerting service, if set up, which receives error reports with personal details removed
- **What do you do with Platform Data?** Only provide the service the person asked for: store the reels they send,
  reply to them, and remind them. No sale, no advertising, no sharing, and no AI training.
- **Requests from public authorities?** If Meta asks about your policy, describe what you'd actually do. For example:
  you only answer legally binding requests, you check they're valid, and you hand over the minimum. Write this
  with your lawyer's help.
- **Deletion:** immediate from the app or chat (`/data-deletion`). Backups clear within 14 days.
- **Data storage location:** the region of your server (e.g. India West, Mumbai, if you followed `GO_LIVE.md`).

## 6. If it's rejected

Meta's rejection says which part failed. The usual fixes:

| Reason | Fix |
|---|---|
| "Couldn't verify the permission is used" / "screencast doesn't show…" | Re-record with that step shown slowly, captioned and in full: the message arriving, then the reply appearing in Instagram. |
| "Unable to test" / "test credentials don't work" | Check the reviewer invite hasn't run out of uses or expired, and that the app is answering. Watch `docker compose -f deploy/docker-compose.yml logs -f stash` while you test from another account. |
| "Privacy policy is inaccessible or incomplete" | Open `/privacy` from a phone on mobile data (not your Wi-Fi), and check that `OPERATOR_NAME` and `CONTACT_EMAIL` are filled in. |
| "No human escalation" | Point to step 8 in the screencast and the `human` command in the reviewer notes. |
| "Business verification required" | Complete it in Business Settings → Security Center, then resubmit. |

Resubmitting is free. Reply in the review thread with what changed.
