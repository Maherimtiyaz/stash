"""The waitlist's own admin page (/waitlist/admin), signed in with WAITLIST_ADMIN_TOKEN."""

ADMIN_HTML = """<!doctype html><html lang='en'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>Stash waitlist admin</title>
<meta name='robots' content='noindex'>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}
body{margin:0;background:#161011;color:#fff1e6;font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{width:min(980px,100% - 32px);margin:40px auto;display:grid;gap:20px}
h1{font-size:28px;margin:0}h1 b{color:#ff5a1f}
.card{border:2px solid #3a2e2f;border-radius:20px;padding:20px;background:#1d1516}
input{font:inherit;color:inherit;background:#231a1b;border:2px solid #3a2e2f;border-radius:12px;padding:10px 12px;width:100%}
button{font:700 15px system-ui;border:0;border-radius:12px;padding:9px 16px;cursor:pointer;background:#ff5a1f;color:#1a1014}
button.ghost{background:transparent;color:#fff1e6;border:2px solid #3a2e2f}
table{width:100%;border-collapse:collapse;font-size:15px}th,td{text-align:left;padding:8px;border-bottom:1px solid #3a2e2f}
th{color:#c9b3aa;font-weight:600}.muted{color:#c9b3aa}.err{color:#ff8f7d}.mono{font-family:ui-monospace,Menlo,monospace;font-size:13px;word-break:break-all}
.pill{border:1px solid #ffc83d;color:#ffc83d;border-radius:999px;padding:2px 10px;font-size:13px}
.scroll{overflow-x:auto}.row{display:flex;gap:10px}
</style></head><body><main>
<h1>stash<b>&#10022;</b> waitlist</h1>
<div class='card' id='login'><label>Waitlist admin token<div class='row'><input id='tok' type='password' autocomplete='off'><button id='go' type='button'>Sign in</button></div></label><p id='lerr' class='err'></p></div>
<div class='card' id='app' hidden>
  <p class='muted' style='margin-top:0'>First come, first served. <b>Invite</b> asks the product for a single-use link (valid 14 days) and emails it. If email isn't set up, the link shows here to send yourself.</p>
  <p id='msg' class='mono'></p>
  <div class='scroll'><table id='list'></table></div>
</div>
<script src='/waitlist/admin.js'></script>
</main></body></html>"""

ADMIN_JS = r"""
let TOKEN='';try{TOKEN=sessionStorage.getItem('waitlist_admin')||''}catch(e){}
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(path,opts={}){const r=await fetch(path,{...opts,headers:{'Authorization':'Bearer '+TOKEN}});
 if(r.status===401)throw new Error('Wrong admin token.');const j=await r.json();if(!r.ok)throw new Error(j.detail||'Failed');return j}
async function load(){const d=await api('/waitlist/api/signups');
 $('list').innerHTML='<tr><th>#</th><th>Email</th><th>Instagram</th><th>Joined</th><th></th></tr>'+(d.signups.length?d.signups.map(x=>`<tr><td>${x.position}</td><td>${esc(x.email)}</td><td>${x.handle?'@'+esc(x.handle):'<span class=muted>none</span>'}</td><td class=mono>${esc(x.created_at.slice(0,10))}</td><td>${x.invited_at?`<span class=pill>invited ${esc(x.invited_at.slice(0,10))}</span>`:(d.can_invite?`<button data-id="${x.id}">Invite</button>`:'<span class=muted>set WAITLIST_CORE_URL to invite</span>')}</td></tr>`).join(''):'<tr><td colspan=5 class=muted>Nobody yet.</td></tr>')}
document.addEventListener('click',async e=>{const b=e.target.closest('button[data-id]');if(!b)return;b.disabled=true;
 try{const r=await api(`/waitlist/api/signups/${b.dataset.id}/invite`,{method:'POST'});$('msg').textContent=(r.emailed?'Emailed. Link: ':'Email is not set up, so send this link yourself: ')+r.url;load()}
 catch(err){$('msg').textContent=err.message;b.disabled=false}});
async function signin(){TOKEN=$('tok').value||TOKEN;try{await load();try{sessionStorage.setItem('waitlist_admin',TOKEN)}catch(e){}$('login').hidden=true;$('app').hidden=false}catch(e){$('lerr').textContent=e.message}}
$('go').onclick=signin;if(TOKEN)signin();
"""
