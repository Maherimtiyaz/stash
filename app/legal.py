"""Privacy policy, terms and data-deletion instructions, served at /privacy, /terms and /data-deletion.

Every statement here describes what the code actually does. Change the code, change the page.
The operator's name and contact address come from OPERATOR_NAME and CONTACT_EMAIL.
"""
from html import escape

UPDATED = "2 December 2026"

CSS = """
:root{--ground:#161011;--ground2:#211819;--cream:#fff1e6;--dim:#c9b3aa;--faint:#3a2e2f;--tangerine:#ff5a1f;--sun:#ffc83d;color-scheme:dark}
*{box-sizing:border-box}html{background:var(--ground)}
body{margin:0;color:var(--cream);font:17px/1.65 "DM Sans",system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased;
background:radial-gradient(color-mix(in srgb,var(--cream) 5%,transparent) 1.4px,transparent 1.9px) 0 0/26px 26px,var(--ground)}
.wrap{width:min(760px,100% - 40px);margin:0 auto;padding:28px 0 64px}
header{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:46px}
.wordmark{font:900 26px/1 "Unbounded","Arial Black",system-ui,sans-serif;letter-spacing:-.045em;text-decoration:none;color:inherit}
.wordmark b{color:var(--tangerine);font-size:.7em;vertical-align:top}
nav{display:flex;gap:16px;flex-wrap:wrap;font-size:15px}nav a{color:var(--dim)}nav a[aria-current]{color:var(--cream)}
h1{font:900 clamp(34px,6vw,52px)/1.02 "Unbounded","Arial Black",system-ui,sans-serif;letter-spacing:-.04em;margin:0 0 10px}
.updated{color:var(--dim);margin:0 0 28px}
.lede{font-size:19px;margin:0 0 34px}
h2{font:800 22px/1.2 "Unbounded","Arial Black",system-ui,sans-serif;letter-spacing:-.02em;margin:40px 0 10px}
p,li{color:#e9d9cf}ul,ol{padding-left:22px}li{margin:6px 0}
a{color:var(--sun)}b,strong{color:var(--cream)}
code{font:600 .92em ui-monospace,Menlo,monospace;background:var(--ground2);border:1px solid var(--faint);border-radius:6px;padding:1px 6px;color:var(--cream);white-space:nowrap}
table{width:100%;border-collapse:collapse;margin:8px 0 4px;font-size:15px}th,td{text-align:left;vertical-align:top;padding:10px 8px;border-bottom:1px solid var(--faint)}
th{color:var(--dim);font-weight:600}
.done{border:2px solid var(--sun);border-radius:20px;padding:18px 22px;margin:0 0 30px;background:color-mix(in srgb,var(--sun) 7%,var(--ground))}
.done p{margin:0}
.box{border:2px solid var(--faint);border-radius:20px;padding:6px 22px 14px;margin:18px 0}
footer{margin-top:56px;padding-top:20px;border-top:1px solid var(--faint);color:#8a7470;font-size:14px}
@media (max-width:600px){table,thead,tbody,tr,th,td{display:block}thead{display:none}td{border:0;padding:2px 0}tr{border-bottom:1px solid var(--faint);padding:10px 0}}
"""

PAGES = [("privacy", "Privacy policy"), ("terms", "Terms"), ("data-deletion", "Delete your data")]


def frame(slug: str, title: str, body: str) -> str:
    nav = "".join(f"<a href='/{s}'{' aria-current=page' if s == slug else ''}>{escape(t)}</a>" for s, t in PAGES)
    return f"""<!doctype html><html lang='en'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>{escape(title)} · Stash</title>
<meta name='theme-color' content='#161011'>
<link rel='preconnect' href='https://fonts.googleapis.com'><link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>
<link rel='stylesheet' href='https://fonts.googleapis.com/css2?family=Unbounded:wght@800;900&family=DM+Sans:opsz,wght@9..40,400;9..40,700&display=swap'>
<style>{CSS}</style></head><body><div class='wrap'>
<header><a class='wordmark' href='/'>stash<b>&#10022;</b></a><nav>{nav}</nav></header>
<main>{body}</main>
<footer>Stash is not affiliated with Instagram or Meta.</footer>
</div></body></html>"""


def _who(operator: str, contact: str) -> tuple[str, str]:
    who = escape(operator) if operator else "the person who runs Stash"
    mail = f"<a href='mailto:{escape(contact)}'>{escape(contact)}</a>" if contact else "the contact address on this page"
    return who, mail


def privacy_page(operator: str, contact: str, ig_username: str) -> str:
    who, mail = _who(operator, contact)
    ig = escape(ig_username)
    return frame("privacy", "Privacy policy", f"""
<h1>Privacy policy</h1>
<p class='updated'>Last updated {UPDATED}</p>
<p class='lede'>Stash keeps the Instagram reels and posts you send it organised and findable. To do that it stores a small
amount about you, and nothing more. We don't sell your data, we don't show ads, and there are no analytics or tracking
cookies.</p>
<p>Stash is run by {who} ("we"). Questions or requests: {mail}.</p>

<h2>What we keep, and why</h2>
<table>
<thead><tr><th>What</th><th>Why</th><th>How long</th></tr></thead>
<tbody>
<tr><td><b>Your account:</b> the name you give, an email if you add one, your time zone, and when you joined</td>
<td>To know it's you, send reminders by email if you ask, and show dates on your clock</td><td>Until you delete your account</td></tr>
<tr><td><b>Your Instagram link:</b> the ID Instagram gives your account in chats with @{ig} (not your username or password), and when you last messaged</td>
<td>To match the reels you send to your stash. Instagram only lets us reply for 24 hours after your last message, so we track that</td><td>Until you delete your account</td></tr>
<tr><td><b>Your saves:</b> the link to each reel or post you send, the caption and creator Instagram passes along, and what you add: shelves, piles, notes, plans and reminders</td>
<td>This is your stash</td><td>Until you delete them or your account</td></tr>
<tr><td><b>Imports:</b> if you upload Instagram's data download, only the list of saved posts and collection names is read. Photos, messages and everything else in the file are ignored and never stored</td>
<td>To bring in your old saves</td><td>Until you undo the import or delete your account</td></tr>
<tr><td><b>Messages we send you</b> on Instagram (like "Saved to Travel")</td>
<td>To deliver them, and retry if Instagram is busy</td><td>30 days after sending</td></tr>
<tr><td><b>Message IDs</b> of what you send us (just the ID, not the content)</td>
<td>Instagram sometimes delivers a message twice; this stops double saves</td><td>30 days</td></tr>
<tr><td><b>A note that you asked for a person</b> (your chat ID and the time)</td>
<td>So the bot stays quiet while a person replies to you</td><td>30 days</td></tr>
<tr><td><b>Sign-in links and sessions:</b> stored only as one-way fingerprints (hashes), never the links themselves</td>
<td>To keep you signed in to the web app</td><td>Links expire in 24 hours, sessions in 30 days</td></tr>
<tr><td><b>Notification subscriptions</b> for devices where you turn notifications on</td>
<td>To send reminders to that device</td><td>Until you turn them off or delete your account</td></tr>
<tr><td><b>The waitlist on our home page:</b> your email and, if you give it, your Instagram username</td>
<td>To invite you when there's room</td><td>Deleted 90 days after you're invited; ask us to remove it sooner</td></tr>
<tr><td><b>Server logs,</b> which include IP addresses</td>
<td>To keep the service running and stop abuse (IP addresses also count requests for rate limits, in memory only)</td>
<td>A small rotating log on our server; older lines are overwritten within days</td></tr>
</tbody></table>
<p>If you message @{ig} without an account, we don't store what you send. We only keep the message ID (30 days) and, if you
reply WAITLIST, your Instagram chat ID so we can tell you when there's room.</p>
<p>The web app keeps your session in your browser's local storage so you stay signed in. That's the only thing it stores
on your device.</p>

<h2>Who else handles it</h2>
<ul>
<li><b>Instagram (Meta)</b> delivers the messages you send to @{ig} and our replies, under Instagram's own terms and privacy policy.</li>
<li><b>The cloud provider that hosts our server</b> stores the database and the backups.</li>
<li><b>An email service,</b> only if email is turned on and you gave us an address, delivers reminder and invite emails.</li>
<li><b>Your browser's notification service</b> (Google, Apple or Mozilla, depending on your device) delivers notifications, only if you turn them on.</li>
<li><b>Google Fonts</b> serves the typefaces on our pages, so your browser asks Google for them.</li>
<li><b>An alerting service,</b> if we set one up, tells us when something breaks. Its messages describe the problem, with emails, Instagram IDs and tokens removed.</li>
</ul>
<p>Nobody else gets your data. We don't use it to train AI models, and we don't share it for advertising.</p>

<h2>How we protect it</h2>
<ul>
<li>Everything travels over HTTPS.</li>
<li>Sign-in links and sessions are stored only as hashes, and sign-in links work once.</li>
<li>The waitlist lives in a separate database, with its own login, from the product.</li>
<li>Only the operator can reach the server.</li>
</ul>
<p>Backups stay on our server and are deleted after 14 days.</p>

<h2>Your choices and rights</h2>
<ul>
<li><b>See and download everything:</b> in the app, open <b>Account → Download my data</b> for one file with all of it.</li>
<li><b>Correct it:</b> edit any save, note or pile in the app, or change your email in Reminders.</li>
<li><b>Delete it:</b> delete single saves in the app, or your whole account. See <a href='/data-deletion'>Delete your data</a>.</li>
<li><b>Anything else,</b> including removing your email from the waitlist: write to {mail}. We answer within 30 days.</li>
</ul>
<p>Depending on where you live, laws such as the EU's GDPR or India's Digital Personal Data Protection Act give you these
rights and others, like complaining to your data protection authority. We'll honour them.</p>

<h2>Age</h2>
<p>Stash is for people aged 18 and over.</p>

<h2>Changes</h2>
<p>If we change this policy, we'll update the date at the top. If the change matters, we'll tell members on Instagram or
by email before it takes effect.</p>
""")


def terms_page(operator: str, contact: str, ig_username: str) -> str:
    who, mail = _who(operator, contact)
    ig = escape(ig_username)
    return frame("terms", "Terms", f"""
<h1>Terms</h1>
<p class='updated'>Last updated {UPDATED}</p>
<p class='lede'>The short version: Stash is an invite-only beta for organising the reels you save. Use it kindly, keep
your sign-in links to yourself, and you can leave and take your data any time.</p>
<p>These terms are between you and {who}, who runs Stash. By using Stash you agree to them and to the
<a href='/privacy'>privacy policy</a>.</p>

<h2>1. The service</h2>
<p>You send reels and posts to @{ig} on Instagram, and Stash files them, makes them searchable and reminds you about them.
It's a beta: features may change, and it may sometimes be unavailable. If we ever close Stash, we'll tell you in advance
so you can download your data.</p>

<h2>2. Your account</h2>
<p>Stash is invite-only and for people aged 18 and over. One account per person. Sign-in links and codes are personal:
don't share them. You're responsible for what happens through your account.</p>

<h2>3. Your content</h2>
<p>Your saves, notes and piles are yours. You let us store and process them only to run Stash for you. Stash keeps links
to reels and posts, not copies of the videos. Those belong to their creators, and Instagram's terms apply to them.</p>

<h2>4. Using Stash fairly</h2>
<p>Don't use Stash to break the law or anyone's rights. Don't try to get into other people's accounts or our systems,
overload the service, or scrape it with automated tools. We may suspend an account that does, and we'll tell you why.</p>

<h2>5. Instagram</h2>
<p>Stash is not affiliated with, endorsed by or sponsored by Instagram or Meta. Your use of Instagram follows Instagram's
own terms. If Instagram changes or stops what Stash relies on, parts of Stash may stop working.</p>

<h2>6. Leaving</h2>
<p>You can delete your account whenever you like (<a href='/data-deletion'>here's how</a>). We may end your access if you
break these terms. Either way, you can download your data first.</p>

<h2>7. No guarantees</h2>
<p>Stash is provided as it is, during a beta. We work to keep it reliable, but we can't promise every reminder will
arrive or that the service will always be up. As far as the law allows, we aren't liable for indirect losses from using
Stash. Nothing here limits rights you have by law that can't be limited.</p>

<h2>8. Changes and contact</h2>
<p>If we change these terms, we'll update the date at the top and tell members about important changes before they take
effect. Questions: {mail}.</p>
""")


def deletion_page(operator: str, contact: str, ig_username: str, done: bool = False) -> str:
    _, mail = _who(operator, contact)
    ig = escape(ig_username)
    banner = ("<div class='done' role='status'><p><b>Your account is deleted.</b> Your saves, piles, notes and reminders "
              "are gone, and your Instagram is no longer linked. Thanks for trying Stash.</p></div>") if done else ""
    return frame("data-deletion", "Delete your data", f"""
{banner}
<h1>Delete your data</h1>
<p class='updated'>Last updated {UPDATED}</p>
<p class='lede'>You can delete your Stash account and everything in it at any time, in any of three ways. It happens
straight away and can't be undone, so download a copy first if you want one.</p>

<div class='box'>
<h2>1. In the app</h2>
<p>Open Stash, tap <b>Account</b> at the top, and under <b>Delete my account</b> type <code>DELETE MY STASH</code>, then
<b>Delete</b>. (<b>Download my data</b> is just above it.)</p>
</div>
<div class='box'>
<h2>2. On Instagram</h2>
<p>Send <code>delete my account</code> to @{ig}. Stash replies with how many saves you have. To confirm, reply
<code>DELETE MY STASH</code> within 15 minutes. This works even if you can't sign in to the app.</p>
</div>
<div class='box'>
<h2>3. By email</h2>
<p>Write to {mail} from the email on your account, or tell us your Instagram username. We'll delete it within 30 days
and confirm by email.</p>
</div>

<h2>What gets deleted</h2>
<ul>
<li>Your account: name, email and time zone</li>
<li>The link between Stash and your Instagram account</li>
<li>Every save, pile, note, plan and reminder, and the record of your imports</li>
<li>Your sign-in sessions and the devices you turned notifications on for</li>
<li>The messages Stash sent you, and any waitlist entry for your Instagram account</li>
</ul>
<p>Copies in our backups are deleted automatically within 14 days. Instagram keeps its own copy of your chat with @{ig};
delete that conversation in Instagram if you want it gone too.</p>

<h2>No account?</h2>
<p>If you messaged @{ig} without an account, send it <code>delete my data</code> and anything we kept (like a waitlist
spot) is deleted. To remove your email from the home page waitlist, write to {mail}.</p>
""")
