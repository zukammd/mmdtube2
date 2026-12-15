#!/usr/bin/env python3
"""Fetch videos via the YouTube Data API, tag them, build the static site in site/."""
import json, os, re, html, shutil, urllib.request, urllib.parse
from collections import Counter

KEY = os.environ.get("YT_API_KEY")
BASE = os.environ.get("SITE_URL", "https://example.com").rstrip("/")
esc = html.escape

def api(path, **q):
    url = f"https://www.googleapis.com/youtube/v3/{path}?" + urllib.parse.urlencode({**q, "key": KEY})
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)

def load(path):
    if not os.path.exists(path): return {}
    with open(path, encoding="utf-8") as f: return json.load(f)

def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=1)

def channels():
    for line in open("channels.txt", encoding="utf-8"):
        c = line.strip()
        if c and not c.startswith("#"): yield c, re.sub(r"[^\w@-]", "_", c)

def fetch():
    tax = load("taxonomy.json")
    for c, slug in channels():
        out = {}
        try:
            q = {"id": c} if c.startswith("UC") else {"forHandle": c}
            ch = api("channels", part="contentDetails", **q)["items"][0]
            page = {"playlistId": ch["contentDetails"]["relatedPlaylists"]["uploads"]}
            while True:
                pl = api("playlistItems", part="contentDetails", maxResults=50, **page)
                ids = ",".join(i["contentDetails"]["videoId"] for i in pl["items"])
                for v in api("videos", part="snippet,contentDetails,statistics,status", id=ids)["items"] if ids else []:
                    s, d = v["snippet"], v["contentDetails"]
                    if d.get("contentRating", {}).get("ytRating") == "ytAgeRestricted": continue
                    if not v["status"].get("embeddable"): continue
                    text = "\n".join([s["title"], s.get("description", ""), *s.get("tags", [])])
                    out[v["id"]] = {"title": s["title"], "creator": s["channelTitle"],
                        "date": s["publishedAt"][:10], "tags": tag(s["channelTitle"], text, tax)}
                if "nextPageToken" not in pl: break
                page["pageToken"] = pl["nextPageToken"]
            save(f"data/auto/{slug}.json", out)
            manual = load(f"data/manual/{slug}.json")   # existing entries are never overwritten
            for i, v in out.items():
                manual.setdefault(i, {"title": v["title"], "verified": False, "tags": v["tags"]})
            save(f"data/manual/{slug}.json", manual)
        except Exception as e:
            print("Skipped", c, "-", str(e).replace(KEY, "***"))

def has(text, kw):
    kw = kw.lower()
    if kw.isascii():
        return re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", text) is not None
    return kw in text

def tag(creator, raw, tax):
    low = raw.lower()
    tags = {"creator": [creator]}
    for cat, rule in tax.items():
        found = [n for n, kws in rule.get("tags", {}).items() if any(has(low, k) for k in kws)]
        if "Non watermark" in found: found = [f for f in found if f != "Watermark"]
        for label in rule.get("credit", []):
            for m in re.finditer(rf"^\W*{re.escape(label)}\s*[:：]\s*(.+)$", raw, re.I | re.M):
                name = re.sub(r"https?://\S+", "", m[1]).strip(" -|/　")
                if 1 < len(name) <= 40: found.append(name)
        tags[cat] = list(dict.fromkeys(found))
    return tags

def collect():
    mode = load("settings.json").get("data_mode", "mixed")
    assert mode in ("auto", "verified", "mixed"), "data_mode: auto, verified or mixed"
    videos = []
    for _, slug in channels():
        manual = load(f"data/manual/{slug}.json")
        for i, v in load(f"data/auto/{slug}.json").items():
            m = manual.get(i, {})
            ok = m.get("verified") is True
            if mode == "verified" and not ok: continue
            tags = m["tags"] if ok and mode != "auto" else v["tags"]
            videos.append({**v, "id": i, "tags": {"creator": [v["creator"]], **tags}})
    return videos

CSS = """:root{--bg:#f6f8fb;--card:#fff;--ink:#182033;--mute:#4d5870;--accent:#3b2fb5;--key:#c2255c;color-scheme:light}
@media(prefers-color-scheme:dark){:root{--bg:#141826;--card:#1e2336;--ink:#e9ecf5;--mute:#b4bbd0;--accent:#aaa2ff;--key:#ff7aa8;color-scheme:dark}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.45 "Trebuchet MS",system-ui,sans-serif}
header,main,footer{max-width:1280px;margin:auto;padding:12px 16px}h1{margin:0 0 8px;font-size:1.6rem;color:var(--accent)}
input,select,button{font:inherit;padding:10px;border:1px solid var(--mute);border-radius:6px;background:var(--card);color:var(--ink);max-width:100%}
#q{width:100%}.f{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
#g{display:grid;gap:20px 14px;grid-template-columns:repeat(auto-fill,minmax(min(260px,100%),1fr));padding:0;list-style:none}
#g a{color:inherit;text-decoration:none;display:block}#g img{width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;border-radius:8px}
#g h2{font-size:1rem;margin:6px 0 2px;overflow-wrap:anywhere}#g p{margin:0;color:var(--mute);font-size:.875rem}#g p::before{content:"◆ ";color:var(--key)}
dialog{width:min(960px,96vw);padding:8px;border:0;border-radius:10px;background:var(--card);color:var(--ink)}iframe{width:100%;aspect-ratio:16/9;border:0}
:focus-visible{outline:3px solid var(--key);outline-offset:2px}"""

JS = """const $=s=>document.querySelector(s),g=$('#g'),q=$('#q'),more=$('#more'),d=$('dialog');
let db,n=24;const sel=[...document.querySelectorAll('select')];
const load=()=>db||=fetch('data.json').then(r=>r.json());
const el=(t,x)=>{const e=document.createElement(t);if(x)e.textContent=x;return e};
function card(v){const li=el('li'),a=el('a'),i=el('img');a.href='https://www.youtube.com/watch?v='+v[0];
i.src=`https://i.ytimg.com/vi/${v[0]}/mqdefault.jpg`;i.alt='';i.width=320;i.height=180;i.loading='lazy';
a.append(i,el('h2',v[1]),el('p',v[2]));li.append(a);return li}
const match=(v,skip,t)=>(v[1]+' '+v[3].join(' ')).toLowerCase().includes(t)&&sel.every(s=>s===skip||!s.value||v[3].includes(s.value));
function facets(all,t){for(const s of sel){const p=s.dataset.c+':',c=new Map,cur=s.value;
for(const v of all)if(match(v,s,t))for(const x of v[3])if(x.startsWith(p))c.set(x,(c.get(x)||0)+1);
if(cur&&!c.has(cur))c.set(cur,0);
const o=[...c].sort((a,b)=>(b[0]===cur)-(a[0]===cur)||b[1]-a[1]).slice(0,200);
s.replaceChildren(new Option('All: '+s.dataset.c,''),...o.map(([x,k])=>new Option(`${x.slice(p.length)} (${k})`,x)));
s.value=cur;s.hidden=!o.length}}
async function show(reset){const all=await load();if(reset)n=24;const t=q.value.trim().toLowerCase();
const list=all.filter(v=>match(v,null,t));facets(all,t);
g.replaceChildren(...list.slice(0,n).map(card));more.hidden=list.length<=n;$('#count').textContent=list.length+' videos'}
q.oninput=()=>show(1);sel.forEach(s=>s.onchange=()=>show(1));more.onclick=()=>{n+=24;show()};
$('#clear').onclick=()=>{q.value='';sel.forEach(s=>s.value='');show(1)};
g.onclick=e=>{const a=e.target.closest('a');if(!a||e.ctrlKey||e.metaKey)return;e.preventDefault();
const f=el('iframe');f.src='https://www.youtube-nocookie.com/embed/'+new URL(a.href).searchParams.get('v')+'?autoplay=1';
f.title=a.querySelector('h2').textContent;f.allow='autoplay; fullscreen';$('#p').replaceChildren(f);d.showModal()};
d.onclose=()=>$('#p').replaceChildren();"""

def build(videos):
    tax = load("taxonomy.json")
    videos.sort(key=lambda v: v["date"], reverse=True)
    rows, count = [], {}
    for v in videos:
        tags = v["tags"]
        for cat, names in tags.items():
            count.setdefault(cat, Counter()).update(names)
        rows.append([v["id"], v["title"], v["creator"], [f"{c}:{n}" for c, ns in tags.items() for n in ns]])
    selects = "".join(
        f'<select data-c="{esc(c)}" aria-label="{esc(c)}"><option value="">All: {esc(c)}</option>' +
        "".join(f'<option value="{esc(c+":"+n)}">{esc(n)}</option>' for n, _ in count[c].most_common(200)) +
        "</select>" for c in dict.fromkeys(["creator", *tax, *count]) if count.get(c))
    cards = "".join(
        f'<li><a href="https://www.youtube.com/watch?v={r[0]}"><img src="https://i.ytimg.com/vi/{r[0]}/mqdefault.jpg" alt="" width="320" height="180" '
        f'{"fetchpriority=high" if i == 0 else "loading=lazy" if i > 3 else ""}><h2>{esc(r[1])}</h2><p>{esc(r[2])}</p></a></li>'
        for i, r in enumerate(rows[:24]))
    desc = "MMD (MikuMikuDance) videos by creator, character, song, motion and stage."
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MMDTube: MMD video catalog</title><meta name="description" content="{desc}"><link rel="canonical" href="{BASE}/">
<meta property="og:title" content="MMDTube"><meta property="og:description" content="{desc}"><meta property="og:url" content="{BASE}/">
<link rel="icon" href="data:,"><link rel="preconnect" href="https://i.ytimg.com"><style>{CSS}</style></head><body>
<header><h1>MMDTube</h1><input id="q" type="search" aria-label="Search videos" placeholder="Search title, character, song"><div class="f">{selects}<button id="clear" type="button">Clear filters</button></div></header>
<main><p id="count" role="status">{len(rows)} videos</p><ul id="g">{cards}</ul><button id="more"{" hidden" if len(rows) <= 24 else ""}>Show more</button></main>
<dialog aria-label="Video player"><div id="p"></div><form method="dialog"><button>Close</button></form></dialog>
<footer><p>Videos belong to their creators and play from YouTube.</p></footer><script>{JS}</script></body></html>"""
    os.makedirs("site", exist_ok=True)
    files = {"index.html": page, "data.json": json.dumps(rows, ensure_ascii=False, separators=(",", ":")),
        "robots.txt": f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n",
        "sitemap.xml": f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{BASE}/</loc></url></urlset>'}
    for name, body in files.items():
        open("site/" + name, "w", encoding="utf-8").write(body)
    print(len(rows), "videos -> site/")

if __name__ == "__main__":
    if KEY: fetch()
    build(collect())
