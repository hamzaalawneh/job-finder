"""Build the web page (site/index.html) from the list of jobs."""
import html
import os

NEW_DAYS = 2  # a job is badged "new" for this many days after it was first seen

CSS = """
:root{--bg:#f6f7f9;--card:#fff;--text:#1a1d21;--muted:#5f6b7a;--line:#e3e6ea;--accent:#2457d6;--new:#0b7a45}
@media(prefers-color-scheme:dark){:root{--bg:#14171b;--card:#1d2127;--text:#e8ebef;--muted:#9aa5b1;--line:#2c323a;--accent:#7aa2ff;--new:#4cc38a}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:960px;margin:0 auto;padding:16px}
h1{font-size:1.4rem;margin:8px 0 2px}
.sub{color:var(--muted);font-size:.9rem;margin:0 0 14px}
input[type=search]{width:100%;padding:12px 14px;font-size:1rem;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--text);margin-bottom:14px}
.grid{display:grid;grid-template-columns:1fr;gap:10px}
@media(min-width:720px){.grid{grid-template-columns:1fr 1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}
.card h2{font-size:1.02rem;margin:0 0 4px}
.meta{color:var(--muted);font-size:.88rem}
.badge{display:inline-block;font-size:.72rem;font-weight:600;color:#fff;background:var(--new);border-radius:6px;padding:1px 6px;margin-left:6px;vertical-align:middle}
a.apply{display:inline-block;margin-top:10px;color:var(--accent);font-weight:600;text-decoration:none}
a.apply:hover{text-decoration:underline}
.empty{color:var(--muted);padding:24px 0;text-align:center}
.sechead{font-size:1.15rem;margin:22px 0 10px;padding-bottom:6px;border-bottom:2px solid var(--line)}
.sechead small{color:var(--muted);font-weight:400;font-size:.85rem}
.secempty{color:var(--muted);font-size:.9rem;margin:0 0 6px}
ul.manual{margin:8px 0 0;padding-left:20px}ul.manual li{margin:4px 0}ul.manual a{color:var(--accent)}
.card.applied{opacity:.62;border-style:dashed}
.tag-applied{display:none;font-size:.72rem;font-weight:600;color:var(--muted);border:1px solid var(--line);border-radius:6px;padding:0 6px;margin-left:6px;vertical-align:middle}
.card.applied .tag-applied{display:inline-block}
.actions{display:flex;gap:14px;align-items:center;margin-top:10px}
.actions a.apply{margin-top:0}
button.mark{background:none;border:0;padding:0;font:inherit;font-size:.85rem;color:var(--muted);cursor:pointer;text-decoration:underline}
.bar{display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin:-4px 0 6px;color:var(--muted);font-size:.88rem}
.bar label{cursor:pointer}
details{margin-top:22px;color:var(--muted);font-size:.85rem}
"""

JS = """
const KEY='jobfinder.applied.v1';
const q=document.getElementById('q');
const hideBox=document.getElementById('hide');
const countEl=document.getElementById('appliedCount');
function load(){try{return new Set(JSON.parse(localStorage.getItem(KEY)||'[]'));}catch(e){return new Set();}}
function save(s){try{localStorage.setItem(KEY,JSON.stringify([...s]));}catch(e){}}
let applied=load();
function refresh(){
  const t=q.value.toLowerCase().trim();
  const hide=hideBox.checked;
  let shown=0,nApplied=0;
  document.querySelectorAll('.card').forEach(c=>{
    const isA=applied.has(c.dataset.id);
    if(isA)nApplied++;
    c.classList.toggle('applied',isA);
    c.querySelector('button.mark').textContent=isA?'Undo':'Mark as applied';
    const ok=c.dataset.text.includes(t)&&!(hide&&isA);
    c.style.display=ok?'':'none';
    if(ok)shown++;
  });
  document.querySelectorAll('.sec').forEach(s=>{
    s.style.display=s.querySelector('.card:not([style*="display: none"])')||!s.querySelector('.card')?'':'none';
  });
  countEl.textContent=nApplied+' applied';
  document.getElementById('none').style.display=shown||!document.querySelector('.card')?'none':'';
}
document.addEventListener('click',e=>{
  const a=e.target.closest('a.apply');
  const b=e.target.closest('button.mark');
  if(a){applied.add(a.closest('.card').dataset.id);save(applied);refresh();}
  if(b){
    const id=b.closest('.card').dataset.id;
    if(applied.has(id))applied.delete(id);else applied.add(id);
    save(applied);refresh();
  }
});
q.addEventListener('input',refresh);
hideBox.addEventListener('change',refresh);
refresh();

(function(){
  const el=document.getElementById('lastcheck');
  const host=location.hostname, parts=location.pathname.split('/').filter(Boolean);
  if(!host.endsWith('.github.io')||!parts.length)return;
  const owner=host.split('.')[0], repo=parts[0];
  fetch('https://api.github.com/repos/'+owner+'/'+repo+'/actions/workflows/daily.yml/runs?status=completed&per_page=1')
    .then(r=>r.ok?r.json():Promise.reject(r.status))
    .then(d=>{
      const run=(d.workflow_runs||[])[0]; if(!run)return;
      const t=new Date(run.updated_at);
      const when=t.toLocaleString('en-GB',{timeZone:'Asia/Amman',weekday:'short',hour:'2-digit',minute:'2-digit'});
      const mins=Math.round((Date.now()-t)/60000);
      const ago=mins<60?mins+' min ago':Math.round(mins/60)+' h ago';
      const ok=run.conclusion==='success';
      el.textContent='Last checked '+when+' Jordan time ('+ago+')'+(ok?'':' \u2014 that run FAILED');
      if(!ok||mins>180)el.style.color='#c0392b';
    })
    .catch(()=>{el.textContent='';});
})();
"""


def _card(job, first_seen, today):
    e = html.escape
    is_new = (today - first_seen).days < NEW_DAYS
    badge = '<span class="badge">NEW</span>' if is_new else ""
    posted = job["posted"] or "date unknown"
    text = f"{job['title']} {job['company']} {job['location']}".lower()
    return (
        f'<div class="card" data-id="{e(job["id"], quote=True)}" data-text="{e(text, quote=True)}">'
        f"<h2>{e(job['title'])}{badge}<span class=\"tag-applied\">Applied</span></h2>"
        f'<div class="meta">{e(job["company"])} &middot; {e(job["location"])}'
        f" &middot; posted {e(posted)}</div>"
        f'<div class="actions"><a class="apply" href="{e(job["url"], quote=True)}" target="_blank" '
        f'rel="noopener noreferrer">View &amp; apply &rarr;</a>'
        f'<button type="button" class="mark">Mark as applied</button></div>'
        f"</div>"
    )


def _section(name, jobs, first_seen, today):
    # Newest first; jobs with no posted date go last.
    ordered = sorted(jobs, key=lambda j: j["posted"] or "", reverse=True)
    n = len(ordered)
    cards = "".join(_card(j, first_seen[j["id"]], today) for j in ordered)
    body = f'<div class="grid">{cards}</div>' if n else (
        '<p class="secempty">No matching jobs right now.</p>'
    )
    return (
        f'<section class="sec"><h3 class="sechead">{html.escape(name)} '
        f"<small>{n} role{'s' if n != 1 else ''}</small></h3>{body}</section>"
    )


def build_page(sections, first_seen, statuses, today, updated_at, manual_links=()):
    """sections: ordered list of (name, [job dicts]). first_seen: {job id: date}.

    Returns the HTML string.
    """
    total = sum(len(js) for _, js in sections)
    cards = "".join(_section(name, js, first_seen, today) for name, js in sections)
    status_html = "<br>".join(html.escape(s) for s in statuses)
    manual_html = "".join(
        f'<li><a href="{html.escape(m["url"], quote=True)}" target="_blank" '
        f'rel="noopener noreferrer">{html.escape(m["name"])}</a> '
        f'<small>({html.escape(m["country"])})</small></li>'
        for m in manual_links
    )
    manual_block = (
        '<details open><summary>Check by hand (no job list I can read)</summary>'
        f'<ul class="manual">{manual_html}</ul></details>'
        if manual_html
        else ""
    )
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>Job Finder</title>
<style>{CSS}</style>
</head><body><div class="wrap">
<h1>Job Finder</h1>
<p class="sub">{total} open matching role{"s" if total != 1 else ""} &middot; list changed {html.escape(updated_at)}<br><span id="lastcheck"></span></p>
<input id="q" type="search" placeholder="Filter by title, company or location" autocomplete="off">
<div class="bar"><span id="appliedCount">0 applied</span>
<label><input type="checkbox" id="hide"> Hide applied</label></div>
{cards}
<p id="none" class="empty" style="display:none">No jobs match your filter.</p>
{manual_block}
<details><summary>Sources checked</summary><p>{status_html}</p></details>
</div><script>{JS}</script></body></html>
"""


def write_site(page_html, out_dir="site"):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "index.html")
    with open(path, "w") as f:
        f.write(page_html)
    return path
