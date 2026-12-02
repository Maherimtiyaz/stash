"""The public home page: what Stash is, and the waitlist form.

Brand: "Stash after dark", the app's dark theme as an editorial page. Deep ink ground,
cream type with room to breathe, the tangerine twinkle star as the one hero mark,
hand-drawn sun-yellow strokes, and the shelf colours as the only other colour.
Unbounded for display, DM Sans for text. No JavaScript: the form posts, the server
answers, and every animation is CSS (and stops for people who prefer less motion).
"""
from html import escape

STAR = ("<svg class='star' viewBox='-60 -60 120 120' aria-hidden='true'><circle r='34' class='star-glow'/>"
        "<path d='M0 -50 C5 -14 14 -5 50 0 C14 5 5 14 0 50 C-5 14 -14 5 -50 0 C-14 -5 -5 -14 0 -50 Z'/></svg>")
RING = "M62 4 C22 0 2 12 4 24 C7 38 64 42 92 30 C104 22 92 6 48 6"
UNDER = "M2 26 Q28 18 52 24 T98 20"
SHELVES = {"travel": ("Travel", "var(--sun)"), "recipe": ("Recipes", "var(--pink)"),
           "gym": ("Gym", "var(--mint)"), "tech": ("Tech", "var(--cobalt)")}


def stroke(cls: str, d: str) -> str:
    return (f"<svg class='stroke {cls}' viewBox='0 0 100 40' preserveAspectRatio='none' aria-hidden='true'>"
            f"<path pathLength='1' d='{d}'/></svg>")


def cover_art(kind: str) -> str:
    """A drawn reel cover per shelf (viewBox 90x120), same drawings as the launch film."""
    ink = "stroke='#2a1f20' stroke-width='3' stroke-linejoin='round' stroke-linecap='round'"
    s = "<svg viewBox='0 0 90 120' preserveAspectRatio='xMidYMid slice' aria-hidden='true'>"
    if kind == "travel":
        return (s + "<rect width='90' height='120' fill='#ffe2a6'/><circle cx='60' cy='40' r='15' fill='#ff5a1f' "
                + ink + "/><path d='M0 72 Q22 64 45 72 T90 70 V120 H0 Z' fill='#2b3a8f'/>"
                "<path d='M6 88 Q24 82 42 88 M50 98 Q66 92 84 98' fill='none' stroke='#fff1e6' stroke-width='2.5' opacity='.5'/>"
                "<path d='M20 78 Q45 88 72 78 L65 85 H27 Z' fill='#ffc83d' " + ink + "/><path d='M38 80 L54 58' " + ink + "/></svg>")
    if kind == "recipe":
        return (s + "<rect width='90' height='120' fill='#ffb3d6'/><ellipse cx='45' cy='82' rx='34' ry='12' fill='#fff7f0' "
                + ink + "/><path d='M17 68 Q45 104 73 68 Z' fill='#ffc83d' " + ink + "/>"
                "<path d='M30 62 q5 -10 0 -18 M45 60 q5 -12 0 -22 M60 62 q5 -10 0 -18' fill='none' " + ink + " opacity='.6'/></svg>")
    if kind == "gym":
        return (s + "<rect width='90' height='120' fill='#9fe3c2'/><rect x='26' y='57' width='38' height='7' rx='3' fill='#8a7470' "
                + ink + "/><rect x='11' y='43' width='15' height='35' rx='4' fill='#ff5a1f' " + ink + "/>"
                "<rect x='64' y='43' width='15' height='35' rx='4' fill='#ff5a1f' " + ink + "/></svg>")
    return (s + "<rect width='90' height='120' fill='#a9b6ff'/><rect x='17' y='40' width='56' height='38' rx='4' fill='#2a1f20' "
            + ink + "/><rect x='22' y='45' width='46' height='28' rx='2' fill='#ffe2a6'/>"
            "<path d='M9 85 H81 L74 78 H16 Z' fill='#fff7f0' " + ink + "/></svg>")


def cover(kind: str, i: int) -> str:
    label, color = SHELVES[kind]
    return (f"<div class='cover' style='--i:{i}'>{cover_art(kind)}"
            f"<span class='tag' style='background:{color}'>{label}</span></div>")


# 40 covers, 9 degrees apart, make the whole wheel; about six show at a time.
WHEEL = (["travel", "recipe", "gym", "tech", "travel", "recipe", "tech", "gym", "recipe", "travel"] * 4)

CSS = """
:root{--ground:#161011;--ground2:#211819;--cream:#fff1e6;--dim:#c9b3aa;--faint:#3a2e2f;--tangerine:#ff5a1f;--sun:#ffc83d;
--mint:#19c37d;--cobalt:#3d5afe;--pink:#ff6fb5;--mark:#ffe14d;--ink:#1a1014;
--display:"Unbounded","Arial Black",system-ui,sans-serif;--body:"DM Sans",system-ui,-apple-system,"Segoe UI",sans-serif;color-scheme:dark}
*{box-sizing:border-box}
html{background:var(--ground)}
body{margin:0;color:var(--cream);font:18px/1.55 var(--body);-webkit-font-smoothing:antialiased;overflow-x:hidden;
background:radial-gradient(color-mix(in srgb,var(--cream) 6%,transparent) 1.4px,transparent 1.9px) 0 0/26px 26px,
radial-gradient(70% 55% at 50% 18%,color-mix(in srgb,var(--tangerine) 9%,transparent),transparent 70%),var(--ground)}
a{color:inherit}
.wrap{width:min(1120px,100% - 40px);margin:0 auto}
header{display:flex;align-items:center;justify-content:space-between;padding:26px 0}
.wordmark{font:900 30px/1 var(--display);letter-spacing:-.045em;display:inline-flex;align-items:flex-start;gap:3px;text-decoration:none}
.wordmark .star{width:20px;height:20px;margin-top:-2px}
.pill{display:inline-block;border:2px solid var(--cream);border-radius:999px;padding:7px 18px 8px;font-size:15px;white-space:nowrap}
.pill.hot{border-color:var(--tangerine)}
.star{display:inline-block;overflow:visible;fill:var(--tangerine)}
.star-glow{fill:var(--tangerine);opacity:.2}
.twinkle{animation:twinkle 6s ease-in-out infinite}
@keyframes twinkle{0%,88%,100%{transform:rotate(0) scale(1)}94%{transform:rotate(90deg) scale(1.3)}}

.hero{position:relative;text-align:center;padding:56px 0 0}
.spark{display:inline-flex;align-items:center;gap:22px;font-size:clamp(22px,3.4vw,30px);color:var(--cream);margin-bottom:34px}
.spark .star{width:54px;height:54px}
.w{position:relative;display:inline-block;opacity:0;animation:rise .7s cubic-bezier(.2,.8,.2,1) forwards}
.w1{animation-delay:.25s}.w2{animation-delay:.75s}
.q{display:inline-grid;place-items:center;width:34px;height:34px;border-radius:50%;background:var(--faint);color:var(--dim);font-weight:700;font-size:20px;
opacity:0;animation:pop .45s 1.9s cubic-bezier(.3,1.6,.5,1) forwards}
.stroke{position:absolute;overflow:visible;pointer-events:none}
.stroke path{fill:none;stroke:var(--sun);stroke-width:3.5;stroke-linecap:round;vector-effect:non-scaling-stroke;stroke-dasharray:1;stroke-dashoffset:1;
animation:draw .6s ease-in-out forwards}
.ring{left:-24px;top:-16px;width:calc(100% + 48px);height:calc(100% + 34px)}.ring path{animation-delay:1.25s}
.under{left:-6px;top:72%;width:calc(100% + 12px);height:26px}.under path{animation-delay:1.5s}
h1{font:900 clamp(44px,8.4vw,104px)/.98 var(--display);letter-spacing:-.045em;margin:0 auto;max-width:13ch;text-wrap:balance}
h1 .mark{position:relative;white-space:nowrap}
h1 .mark::after{content:"";position:absolute;left:-.06em;right:-.06em;bottom:.04em;height:.32em;background:var(--tangerine);opacity:.85;z-index:-1;
transform-origin:0 50%;transform:scaleX(0);animation:swipe .7s 2.3s ease-in-out forwards;border-radius:.08em}
h1 .mark{isolation:isolate;z-index:0}
.lede{font-size:clamp(18px,2.1vw,21px);color:var(--dim);max-width:34em;margin:26px auto 0;text-wrap:pretty}
.lede b{color:var(--cream);font-weight:700}

form.join{margin:38px auto 0;max-width:560px;display:grid;gap:12px;text-align:left}
.field{display:grid;gap:6px}
.field span{font-size:14px;color:var(--dim)}
input{width:100%;font:inherit;font-size:18px;color:var(--cream);background:var(--ground2);border:2px solid var(--faint);border-radius:16px;padding:15px 18px;outline:none;transition:border-color .15s}
input::placeholder{color:#8a7470}
input:focus{border-color:var(--sun)}
.row{display:grid;grid-template-columns:1fr auto;gap:10px}
button{font:700 18px var(--body);color:var(--ink);background:var(--tangerine);border:0;border-radius:16px;padding:0 26px;cursor:pointer;white-space:nowrap;
box-shadow:0 0 0 0 color-mix(in srgb,var(--tangerine) 40%,transparent);transition:transform .12s,box-shadow .2s}
button:hover{box-shadow:0 0 0 6px color-mix(in srgb,var(--tangerine) 22%,transparent)}
button:active{transform:scale(.97)}
button:focus-visible,input:focus-visible,a:focus-visible{outline:3px solid var(--sun);outline-offset:3px}
.fine{font-size:14px;color:var(--dim);text-align:center;margin:6px 0 0}
.err{background:color-mix(in srgb,#ff6b55 16%,var(--ground));border:2px solid #ff6b55;color:#ffd2c9;border-radius:14px;padding:12px 16px;font-size:16px}
.hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}

#join{scroll-margin-top:24px}
.done{margin:38px auto 0;max-width:560px;border:2px solid var(--sun);border-radius:28px;padding:30px 28px;background:color-mix(in srgb,var(--sun) 6%,var(--ground));
animation:rise .6s cubic-bezier(.2,.8,.2,1)}
.done .num{font:900 clamp(56px,10vw,88px)/1 var(--display);letter-spacing:-.04em;color:var(--sun);display:block;margin:6px 0 8px}
.done p{margin:6px 0 0;color:var(--dim)}.done p b{color:var(--cream)}
.done .share{margin-top:18px;font-size:15px}
.done .share code{display:inline-block;background:var(--ground2);border:1px solid var(--faint);border-radius:8px;padding:2px 8px;color:var(--cream);font-size:15px;user-select:all}

.wheel-stage{position:relative;height:330px;margin-top:64px;overflow:hidden;
-webkit-mask-image:linear-gradient(90deg,transparent,#000 14%,#000 86%,transparent);mask-image:linear-gradient(90deg,transparent,#000 14%,#000 86%,transparent)}
.wheel{position:absolute;left:50%;top:40px;width:0;height:0;animation:spin 160s linear infinite}
.cover{position:absolute;left:-85px;top:0;width:170px;height:240px;border:3px solid var(--cream);border-radius:18px;overflow:hidden;background:#fff7f0;
transform-origin:85px 1300px;transform:rotate(calc(var(--i) * 9deg));box-shadow:0 20px 40px rgba(0,0,0,.45)}
.cover svg{display:block;width:100%;height:100%}
.tag{position:absolute;left:10px;bottom:10px;font:700 12px var(--body);letter-spacing:.06em;text-transform:uppercase;color:var(--ink);padding:4px 10px;border-radius:999px;border:2px solid var(--ink)}
.wheel-label{position:absolute;left:50%;top:0;transform:translateX(-50%);z-index:2;background:color-mix(in srgb,var(--ground) 75%,transparent);backdrop-filter:blur(6px)}
@keyframes spin{from{transform:rotate(0)}to{transform:rotate(-360deg)}}

section{padding:110px 0 0}
.eyebrow{font-size:15px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);margin:0 0 14px}
h2{font:900 clamp(34px,5vw,60px)/1.02 var(--display);letter-spacing:-.04em;margin:0}
.echo{position:relative;text-align:center;padding-top:150px}
.echo .copy{position:absolute;left:0;right:0;text-align:center;white-space:nowrap;font:900 clamp(34px,5vw,60px)/1.02 var(--display);letter-spacing:-.04em;color:var(--cream);pointer-events:none}
.echo .copy:nth-child(1){top:0;opacity:.07;transform:scale(.62)}.echo .copy:nth-child(2){top:34px;opacity:.11;transform:scale(.7)}
.echo .copy:nth-child(3){top:70px;opacity:.17;transform:scale(.79)}.echo .copy:nth-child(4){top:108px;opacity:.27;transform:scale(.88)}
.echo h2{position:relative;display:inline-block}
.echo h2 .stroke{left:0;top:92%;width:100%;height:30px}
.echo h2 .stroke path{animation:none;stroke-dasharray:none}

.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:22px;margin-top:64px}
.step{border:2px solid var(--faint);border-radius:28px;padding:26px;background:color-mix(in srgb,var(--cream) 3%,var(--ground));display:flex;flex-direction:column;gap:14px}
.step h3{font:800 26px/1.1 var(--display);letter-spacing:-.03em;margin:0;display:flex;align-items:baseline;gap:12px}
.step h3 small{font:700 14px var(--body);color:var(--tangerine);letter-spacing:.08em}
.step p{margin:0;color:var(--dim)}
.demo{height:190px;border-radius:20px;background:var(--ground2);position:relative;overflow:hidden;display:grid;place-items:center}
.bubble{position:absolute;left:18px;right:18px;padding:12px 16px;border-radius:18px;font-size:16px;line-height:1.3}
.bubble.me{right:18px;left:auto;top:18px;max-width:72%;background:var(--faint);border-bottom-right-radius:6px;display:flex;gap:10px;align-items:center}
.bubble.me .mini{width:34px;height:46px;border-radius:8px;overflow:hidden;border:2px solid var(--cream);flex:none}
.bubble.me .mini svg{width:100%;height:100%;display:block}
.bubble.bot{bottom:18px;max-width:78%;right:auto;background:var(--mark);color:var(--ink);font-weight:700;border-bottom-left-radius:6px}
.chips{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;padding:14px}
.chips span{font:700 13px var(--body);letter-spacing:.06em;text-transform:uppercase;color:var(--ink);padding:7px 13px;border-radius:999px;border:2px solid var(--ink)}
.lens{position:relative;width:120px;height:120px}
.lens .glass{position:absolute;inset:0;border-radius:50%;border:5px solid var(--cream);overflow:hidden;box-shadow:0 0 24px color-mix(in srgb,var(--cream) 24%,transparent)}
.lens .fill{position:absolute;inset:0;display:grid;place-items:center;font:700 16px var(--body);color:var(--ink);transform:translateX(-102%);animation:fill 7.5s infinite}
.lens .fill:nth-child(1){background:var(--sun);animation-delay:0s}.lens .fill:nth-child(2){background:var(--pink);animation-delay:2.5s}
.lens .fill:nth-child(3){background:var(--mint);animation-delay:5s}
.lens .handle{position:absolute;left:96px;top:96px;width:22px;height:66px;border:5px solid var(--cream);border-radius:12px;transform-origin:11px 0;transform:rotate(-45deg);background:var(--ground2)}
.query{position:absolute;top:14px;left:0;right:0;text-align:center;font-size:15px;color:var(--sun);font-weight:700}
@keyframes fill{0%{transform:translateX(-102%)}6%,30%{transform:translateX(0)}36%,100%{transform:translateX(102%)}}

.more{display:grid;grid-template-columns:repeat(2,1fr);gap:22px;margin-top:22px}
.more .step{flex-direction:row;align-items:flex-start;gap:18px}
.more .step .ico{flex:none;width:46px;height:46px;border-radius:14px;display:grid;place-items:center;background:var(--faint);font-size:22px}

.cta{text-align:center;padding:130px 0 60px}
.cta .star{width:46px;height:46px;margin-bottom:18px}
.cta h2 .mark{position:relative;white-space:nowrap}
.cta h2 .stroke{left:-4px;top:80%;width:calc(100% + 8px);height:28px}
.cta h2 .stroke path{animation:none;stroke-dasharray:none}
.cta .pill{margin-top:30px;text-decoration:none;background:var(--tangerine);color:var(--ink);font-weight:700;font-size:18px;padding:13px 28px 14px;border-color:var(--tangerine)}
.cta .pill:hover{box-shadow:0 0 0 6px color-mix(in srgb,var(--tangerine) 22%,transparent)}
footer{border-top:1px solid var(--faint);padding:26px 0 40px;color:#8a7470;font-size:14px;display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap}
footer .wordmark{font-size:18px}footer .wordmark .star{width:12px;height:12px}

@keyframes rise{from{opacity:0;transform:translateY(14px);filter:blur(6px)}to{opacity:1;transform:none;filter:none}}
@keyframes pop{from{opacity:0;transform:scale(.3) rotate(-30deg)}to{opacity:1;transform:none}}
@keyframes draw{to{stroke-dashoffset:0}}
@keyframes swipe{to{transform:scaleX(1)}}
@media (max-width:820px){.steps,.more{grid-template-columns:1fr}.row{grid-template-columns:1fr}button{padding:16px 22px}
.wheel-stage{height:260px}.cover{width:130px;height:184px;left:-65px;transform-origin:65px 1000px}section{padding-top:80px}.echo{padding-top:80px}.echo .copy{display:none}.spark{gap:14px}.spark .star{width:42px;height:42px}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01s!important;animation-delay:0s!important;animation-iteration-count:1!important}
.wheel{animation:none}.lens .fill:nth-child(1){transform:none}}
"""


def landing_page(ig_username: str, joined: dict | None = None, error: str = "", email: str = "", handle: str = "",
                 base_url: str = "") -> str:
    ig = escape(ig_username)
    if joined:
        head = "You're already on the list" if joined["already"] else "You're in line"
        form = f"""
<div class='done' role='status' id='join'>
  <p class='eyebrow' style='margin:0'>{head} ✦</p>
  <span class='num'>#{joined['position']}</span>
  <p>We'll email <b>{escape(joined['email'])}</b> once, when your invite is ready. We let people in in small batches.</p>
  <p class='share'>Know someone with a thousand saved reels? Send them <code>{escape(base_url or '')}/</code></p>
</div>"""
    else:
        err = f"<p class='err' role='alert'>{escape(error)}</p>" if error else ""
        form = f"""
<form class='join' method='post' action='/#join' id='join'>
  {err}
  <label class='field'><span>Email</span>
    <div class='row'><input name='email' type='email' required maxlength='254' autocomplete='email' inputmode='email'
      placeholder='you@example.com' value='{escape(email)}' aria-label='Email'><button type='submit'>Join the waitlist</button></div></label>
  <label class='field'><span>Instagram username (optional, so we know it's you when you DM @{ig})</span>
    <input name='handle' maxlength='31' autocomplete='off' autocapitalize='none' spellcheck='false' placeholder='@yourname' value='{escape(handle)}'></label>
  <label class='hp' aria-hidden='true'>Leave this empty<input name='website' tabindex='-1' autocomplete='off'></label>
  <p class='fine'>Invite-only while we test. One email when it's your turn, nothing else. <a href='/privacy' style='color:inherit'>Privacy</a></p>
</form>"""

    wheel = "".join(cover(k, i) for i, k in enumerate(WHEEL))
    return f"""<!doctype html><html lang='en'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'>
<title>Stash: your saves, finally findable</title>
<meta name='description' content='Send any Instagram reel to @{ig} in a DM. Stash sorts it onto shelves, finds it in a second, and brings it back when you planned it. Invite-only, coming soon.'>
<meta property='og:title' content='Stash: your saves, finally findable'>
<meta property='og:description' content='Saved for later? Stash sorts the reels you save, finds them in a second, and brings them back when you planned them. Join the waitlist.'>
<meta property='og:type' content='website'>
<meta property='og:image' content='{escape(base_url)}/og.png'><meta name='twitter:card' content='summary_large_image'>
<meta name='theme-color' content='#161011'>
<link rel='icon' href='/app/icon-192.png'>
<link rel='preconnect' href='https://fonts.googleapis.com'><link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>
<link rel='stylesheet' href='https://fonts.googleapis.com/css2?family=Unbounded:wght@800;900&family=DM+Sans:opsz,wght@9..40,400;9..40,700&display=swap'>
<style>{CSS}</style></head>
<body>
<div class='wrap'>
<header>
  <a class='wordmark' href='/' aria-label='Stash home'>stash{STAR.replace("class='star'", "class='star twinkle'")}</a>
  <span class='pill hot'>Invite-only · coming soon</span>
</header>

<main>
<div class='hero'>
  <p class='spark' aria-label='Saved for later?'>
    <span class='w w1'>Saved{stroke('ring', RING)}</span>{STAR.replace("class='star'", "class='star twinkle'")}<span class='w w2'>for later{stroke('under', UNDER)}</span><span class='q'>?</span>
  </p>
  <h1>Your saves, <span class='mark'>finally findable.</span></h1>
  <p class='lede'>Send any reel to <b>@{ig}</b> in a DM. Stash sorts it onto a shelf, finds it again in a second, and brings it back when you planned it.</p>
  {form}
  <div class='wheel-stage' aria-hidden='true'>
    <span class='pill wheel-label'>Every reel you ever saved, sorted</span>
    <div class='wheel'>{wheel}</div>
  </div>
</div>

<section class='echo' aria-labelledby='how'>
  <div aria-hidden='true'><div class='copy'>Saved. Sorted. Found.</div><div class='copy'>Saved. Sorted. Found.</div><div class='copy'>Saved. Sorted. Found.</div><div class='copy'>Saved. Sorted. Found.</div></div>
  <h2 id='how'>Saved. Sorted. Found.{stroke('', UNDER)}</h2>

  <div class='steps' style='text-align:left'>
    <div class='step'>
      <div class='demo' aria-hidden='true'>
        <div class='bubble me'><span class='mini'>{cover_art('travel')}</span>Sunset kayaking in Goa</div>
        <div class='bubble bot'>Saved to Travel ✓</div>
      </div>
      <h3><small>01</small>Send it</h3>
      <p>Share a reel to @{ig}, like you'd send it to a friend. Add <b>#goa-trip</b> or <b>remind sat 7pm</b> if you like.</p>
    </div>
    <div class='step'>
      <div class='demo' aria-hidden='true'>
        <div class='chips'><span style='background:var(--sun)'>Travel</span><span style='background:var(--pink)'>Recipes</span><span style='background:var(--mint)'>Gym</span><span style='background:var(--cobalt)'>Tech</span><span style='background:var(--cream)'>Goa trip</span></div>
      </div>
      <h3><small>02</small>Sort it</h3>
      <p>It lands on the right shelf by itself: travel, recipes, gym, tech. Make piles for trips and plans.</p>
    </div>
    <div class='step'>
      <div class='demo' aria-hidden='true'>
        <span class='query'>goa sunset</span>
        <div class='lens'><div class='glass'><div class='fill'>Travel</div><div class='fill'>Recipes</div><div class='fill'>Gym</div></div><div class='handle'></div></div>
      </div>
      <h3><small>03</small>Find it</h3>
      <p>Search what you remember, a word, a place or a creator, and it's there. Or let it find you, the day you planned it.</p>
    </div>
  </div>

  <div class='more' style='text-align:left'>
    <div class='step'><span class='ico' aria-hidden='true'><svg viewBox='0 0 24 24' width='24' height='24' fill='none' stroke='#ffc83d' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'><path d='M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z'/><path d='M10 20.5a2 2 0 0 0 4 0'/></svg></span><div><h3 style='font-size:20px'>Nudges, not noise</h3><p>Plan a save for Saturday and get one reminder, by DM, notification or email.</p></div></div>
    <div class='step'><span class='ico' aria-hidden='true'><svg viewBox='0 0 24 24' width='24' height='24' fill='none' stroke='#ffc83d' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'><path d='M3.5 8 12 4l8.5 4v8L12 20l-8.5-4z'/><path d='M3.5 8 12 12l8.5-4M12 12v8'/></svg></span><div><h3 style='font-size:20px'>Bring your old saves</h3><p>Import the saves you already have from Instagram's download, collections included.</p></div></div>
  </div>
</section>

<section class='cta'>
  {STAR.replace("class='star'", "class='star twinkle'")}
  <h2>Stop losing <span class='mark'>the good ones.{stroke('', UNDER)}</span></h2>
  <a class='pill hot' href='#join'>Join the waitlist</a>
</section>
</main>

<footer>
  <span class='wordmark'>stash{STAR}</span>
  <span>Not affiliated with Instagram or Meta. We only use your email to send your invite. <a href='/privacy'>Privacy</a> · <a href='/terms'>Terms</a></span>
</footer>
</div>
</body></html>"""
