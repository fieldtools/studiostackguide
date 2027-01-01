#!/usr/bin/env python3
"""Build StudioStackGuide static site from data/*.json into dist/. No dependencies."""
import json, re, shutil, html, zlib
from pathlib import Path
R = Path(__file__).parent; D = R/"data"; OUT = R/"dist"
site = json.loads((D/"site.json").read_text()); aff = json.loads((D/"affiliates.json").read_text())
tools = {t["slug"]: t for t in json.loads((D/"tools.json").read_text())}
trades = json.loads((D/"trades.json").read_text())
current_offers = json.loads((D/"current_offers.json").read_text()).get("offers", [])
PAGE_FILES = sorted((D/"pages").glob("*.json"))
pages = [json.loads(p.read_text()) for p in PAGE_FILES]
BASE, LC = site["base_url"].rstrip("/"), site["last_checked"]
from urllib.parse import urlparse, quote
PREFIX = urlparse(BASE).path.rstrip("/")
e = html.escape
urls = []
import subprocess, datetime
TODAY = datetime.date.today().isoformat()
LASTMOD = {}  # sitemap path -> YYYY-MM-DD
def _git(*a):
    try: return subprocess.run(["git", "-C", str(R), *a], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception: return ""
GIT_OK = _git("rev-parse", "--is-shallow-repository") == "false"  # shallow/no git -> data dates only
def gitdate(path):
    """Last commit date of a source file (today if it has uncommitted edits); None if unknown."""
    if not GIT_OK: return None
    rel = str(Path(path).resolve().relative_to(R.resolve()))
    if _git("status", "--porcelain", "--", rel): return TODAY
    return _git("log", "-1", "--format=%cs", "--", rel) or None
def lm(path, *dates):
    ds = [d for d in dates if d]; LASTMOD[path] = max(ds) if ds else LC
def fit_desc(lead, names, tail, limit=155):
    """Hub meta description <= limit chars: drop trailing tool names ("and N more") rather than cutting words."""
    for k in range(len(names), 0, -1):
        lst = ", ".join(names[:k]) + (f" and {len(names)-k} more" if k < len(names) else "")
        d = f"{lead}{lst}. {tail}"
        if len(d) <= limit: return d
    d = f"{lead}{names[0] if names else ''}. {tail}"
    return d if len(d) <= limit else d[:limit].rsplit(" ", 1)[0].rstrip(",.:;") + "."


ICONS = {  # simple original inline SVG paths (24x24, stroke)
 "martial": '<circle cx="12" cy="4" r="2"/><path d="M12 6v7M12 13l-4 8M12 13l4 8M5 9l7 1 7-3M4 14h16"/>',
 "bjj": '<path d="M6 3h12l2 6-4 2v10H8V11L4 9z"/><path d="M8 14h8"/>',
 "dance": '<circle cx="13" cy="4" r="2"/><path d="M13 6l-2 6 4 3-1 6M11 12l-5 2M13 8l5-2"/>',
 "yoga": '<circle cx="12" cy="4" r="2"/><path d="M12 6v8M12 9l-6 3M12 9l6 3M5 20l7-6 7 6"/>',
 "music": '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
}
IMG = {  # header photos (Pexels license: free commercial use, no attribution required); credits in docs/IMAGE-CREDITS.md
 "hero": ("hero-bjj-gym.webp", 1600, 640, "Two jiu-jitsu students grappling on mats in a bright training gym", "RDNE Stock project", "https://www.pexels.com/photo/8611429/"),
 "bjj": ("bjj.webp", 1200, 400, "Jiu-jitsu partners drilling a guard pass on black mats", "RDNE Stock project", "https://www.pexels.com/photo/8611380/"),
 "martial": ("martial-arts.webp", 1200, 400, "Young karate student bowing to an instructor in a dojo", "cottonbro studio", "https://www.pexels.com/photo/a-girl-bowing-in-front-of-a-karate-teacher-7991206/"),
 "dance": ("dance.webp", 1200, 400, "Dancers holding a synchronized pose in a studio", "Pavel Danilyuk", "https://www.pexels.com/photo/dancers-dancing-in-a-studio-6926540/"),
 "yoga": ("yoga.webp", 1200, 400, "Yoga class stretching on red mats in a wood-paneled studio", "Pavel Danilyuk", "https://www.pexels.com/photo/group-of-people-stretching-in-yoga-studio-6339344/"),
 "studio": ("studio-generic.webp", 1200, 400, "Two martial artists training in a dimly lit dojo", "Alireza Heidarpour", "https://www.pexels.com/photo/martial-arts-training-in-dimly-lit-dojo-29393397/"),
 # per-page photos (articles + /tools/ pages); see docs/PAGE-IMAGES.md
 "bjj2": ("bjj-sparring.webp", 1200, 400, "Two women sparring in a jiu-jitsu class", "Павел Гавриков", "https://www.pexels.com/photo/11024533/"),
 "bjj3": ("grappling-drill.webp", 1200, 400, "Instructor and student drilling a grappling position on mats", "RDNE Stock project", "https://www.pexels.com/photo/8611367/"),
 "bjj4": ("mma-group-training.webp", 1200, 400, "Group mixed martial arts class training on gym mats", "Josué Rodríguez", "https://www.pexels.com/photo/35029375/"),
 "bjj5": ("boxing-ring-sparring.webp", 1200, 400, "Two fighters sparring in a boxing ring with heavy bags behind", "RDNE Stock project", "https://www.pexels.com/photo/8611372/"),
 "dance2": ("dance-class.webp", 1200, 400, "Instructor leading a dance class in a bright mirrored studio", "David Awokoya", "https://www.pexels.com/photo/5935969/"),
 "yoga2": ("yoga-class.webp", 1200, 400, "Adults exercising on red mats in a wood-paneled studio", "Pavel Danilyuk", "https://www.pexels.com/photo/6339356/"),
 "martial2": ("karate-kids-class.webp", 1200, 400, "Children in karate uniforms lined up in a dojo with their instructor", "RDNE Stock project", "https://www.pexels.com/photo/7045734/"),
 "martial3": ("karate-instructor.webp", 1200, 400, "Karate instructor in a white gi and black belt in a brick-walled dojo", "RDNE Stock project", "https://www.pexels.com/photo/7045583/"),
 "martial4": ("dojo-focus-pad.webp", 1200, 400, "Student striking a focus pad during dojo training", "RDNE Stock project", "https://www.pexels.com/photo/7045618/"),
 "martial5": ("taekwondo-black-uniform.webp", 1200, 400, "Martial artist in a black embroidered uniform in a dojo", "RDNE Stock project", "https://www.pexels.com/photo/8611376/"),
 "martial6": ("martial-artist-kneeling.webp", 1200, 400, "Martial artist in a black uniform kneeling on a dojo mat", "RDNE Stock project", "https://www.pexels.com/photo/8611366/"),
 "tool-zenplanner": ("gym-coach-tablet.webp", 1200, 400, "Coach checking workout stats on a tablet while members train on heavy bags", "ThisIsEngineering", "https://www.pexels.com/photo/person-holding-black-tablet-3912956/"),
 "calc-frontdesk": ("gym-member-front-desk.webp", 1200, 400, "Smiling member in workout clothes at a fitness studio front desk", "Andrea Piacquadio", "https://www.pexels.com/photo/content-athletic-female-at-reception-desk-in-sports-center-3757950/"),
 "music": ("music-piano-lesson.webp", 1200, 400, "Piano teacher holding sheet music while a student plays a keyboard by the window", "Boris Pavlikovsky", "https://www.pexels.com/photo/teacher-watching-her-student-playing-piano-7714182/"),
 "music2": ("music-guitar-lesson.webp", 1200, 400, "Guitar teacher helping a boy with written notes, acoustic guitars on either side", "Pavel Danilyuk", "https://www.pexels.com/photo/man-giving-a-guitar-lesson-to-a-boy-7521049/"),
 "checklist-coach": ("coach-clipboard-checklist.webp", 1200, 400, "Coach writing notes on a clipboard while a young student looks up at him", "cottonbro studio", "https://www.pexels.com/photo/a-male-coach-talking-to-his-student-7207364/"),
}
PAGE_IMG = {  # explicit picks for existing pages (slug -> IMG key)
 "best-bjj-gym-software": "bjj2", "best-dance-studio-software": "dance2", "best-martial-arts-school-software": "martial2",
 "gymdesk-vs-zen-planner": "yoga2", "martial-arts-software-pricing": "martial5", "martialytics-vs-gymdesk": "martial3",
 "martialytics-vs-kicksite": "martial4", "membership-revenue-calculator": "calc-frontdesk", "software-buying-checklist": "checklist-coach",
 "zen-planner-vs-mindbody": "yoga", "best-music-lesson-studio-software": "music2",
 "tools/martialytics": "martial6", "tools/kicksite": "martial", "tools/gymdesk": "bjj5", "tools/zen-planner": "tool-zenplanner",
 "tools/spark-membership": "martial2", "tools/mass": "bjj", "tools/mindbody": "dance"}
TOPIC_WORDS = [("bjj", r"bjj|jiu.?jitsu|grappl|mma|wrestl|judo|boxing|muay"), ("dance", r"dance|ballet|tap|hip.?hop|cheer"),
 ("yoga", r"yoga|pilates|barre|meditat"), ("martial", r"martial|karate|dojo|taekwondo|kung.?fu|krav|kicksite|martialytics|belt")]
TOPIC_POOL = {"bjj": ["bjj", "bjj2", "bjj3", "bjj4", "bjj5"], "dance": ["dance", "dance2"], "yoga": ["yoga", "yoga2"],
 "martial": ["martial", "martial2", "martial3", "martial4", "martial5", "martial6"]}
DEFAULT_POOL = ["studio", "martial3", "bjj4"]  # generic studio fallback
def page_img(slug, text="", topics=(), explicit=None):
    """Pick a header photo key for a page. Order: page JSON "image" -> PAGE_IMG -> keyword match on
    slug/title -> first listed trade/studio type -> DEFAULT_POOL. Pools rotate by a stable slug hash."""
    if explicit in IMG: return explicit
    if slug in PAGE_IMG: return PAGE_IMG[slug]
    hay = f"{slug} {text}".lower()
    if "music" in topics or re.search(r"music|piano|voice teacher", hay): return "none"  # no in-page header; share_img maps this to the piano photo
    topic = next((k for k, rx in TOPIC_WORDS if re.search(rx, hay)), None)
    topic = topic or next((t for t in topics if t in TOPIC_POOL), None)
    pool = TOPIC_POOL.get(topic, DEFAULT_POOL)
    return pool[zlib.crc32(slug.encode()) % len(pool)]
def page_targets():
    """(path, slug, image key) for every software page; used by the build and the About credits."""
    out = [(f"/{p['slug']}/", p["slug"], page_img(p["slug"], p.get("h1",""), p.get("trades",[]), p.get("image"))) for p in pages]
    out += [(f"/tools/{x['slug']}/", "tools/"+x["slug"], page_img("tools/"+x["slug"], x["name"], x.get("trades",[]), x.get("image"))) for x in tools.values()]
    return out
def pic(key, cls="ph-img", lazy=True):
    if key not in IMG: return ""
    f, w, h, alt, _, _ = IMG[key]
    att = 'loading="lazy" decoding="async"' if lazy else 'fetchpriority="high" decoding="async"'
    ss = f' srcset="/img/{f[:-5]}-800.webp 800w, /img/{f} {w}w" sizes="(max-width: 820px) 100vw, 1100px"' if key == "hero" else ""
    return f'<img class="{cls}" src="/img/{f}"{ss} width="{w}" height="{h}" alt="{e(alt)}" {att}>'
def credits_html():
    uses = {}
    for path, _, k in page_targets(): uses.setdefault(k, []).append(path)
    rows = "".join(f'<tr><td>{e(v[0])}</td><td>{", ".join(e(u) for u in (["Homepage"] if k=="hero" else []) + (["category page"] if k in ICONS else []) + uses.get(k, [])) or "-"}</td><td>{e(v[3])}</td><td>{e(v[4])}</td><td><a href="{e(v[5])}" rel="nofollow noopener">{e(v[5])}</a></td></tr>' for k, v in IMG.items())
    return f'<div class="tw" tabindex="0" role="region" aria-label="Photo credits table"><table><tr><th>File</th><th>Used on</th><th>Alt text</th><th>Photographer</th><th>Source (Pexels)</th></tr>{rows}</table></div>'
def icon(key, cls="ic"):
    return f'<svg class="{cls}" viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{ICONS.get(key,"")}</svg>'
CHECK = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M5 12l5 5 9-10" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>'
CROSS = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>'
def proscons(x):
    if not x.get("pros"): return ""
    return ('<div class="pc"><div><h3 class="pro-h">Pros</h3><ul class="pros">' + "".join(f"<li>{CHECK}{e(p)}</li>" for p in x["pros"]) +
            '</ul></div><div><h3 class="con-h">Cons</h3><ul class="cons">' + "".join(f"<li>{CROSS}{e(c)}</li>" for c in x.get("cons",[])) + '</ul></div></div>')
def toolcard(x, full=False):
    key = x["slug"] if x["slug"] in aff else x["slug"].replace("-","")
    cta = afflink(key, f"Visit {x['name']}") if key in aff else ""
    return (f'<article class="card tool"><h3><a href="/tools/{x["slug"]}/">{x["name"]}</a></h3>'
            f'<p class="bf"><span class="lbl">Best for</span> {e(x.get("best_for","unknown"))}</p>'
            f'<p class="price"><span class="lbl">Starting price</span> {e(x.get("starting_price", x["plans"][0]["monthly_no_commit"]))}</p>'
            + (proscons(x) if full else "") +
            f'<div class="actions">{cta}<a class="btn2" href="/tools/{x["slug"]}/">Pricing details</a></div>'
            f'<p class="src">Source: <a href="{e(x["sources"][0])}" rel="nofollow">vendor pricing page</a> · verified {x.get("last_verified") or LC}</p></article>')
def trustbar(d=None):
    date = f'<span>✔ Last verified {d}</span>' if d else ''
    return f'<p class="trust">{date}<span>✔ Prices linked to vendor sources</span><span><a href="/about/">✔ Our methodology</a></span><span><a href="/disclosure/">Affiliate disclosure</a></span></p><p class="note disc">We may earn a commission if you buy through some links on this site. It doesn&rsquo;t change our rankings. <a href="/disclosure/">Disclosure</a></p>'

# Dated vendor promo notes (data/current_offers.json). Omitted once ends_at (UTC) has passed.
BUILD_AT = None  # set to a timezone-aware UTC datetime to simulate a future build
def now_utc():
    return BUILD_AT or datetime.datetime.now(datetime.timezone.utc)
def offer_end(o):
    if o.get("ends_at"):
        return datetime.datetime.fromisoformat(o["ends_at"].replace("Z", "+00:00"))
    if o.get("remove_on"):  # date-only, omitted on or after this UTC date (TradeStackGuide-style)
        return datetime.datetime.combine(datetime.date.fromisoformat(o["remove_on"]), datetime.time.min, tzinfo=datetime.timezone.utc)
    return None
OFFERS_BY_ID = {o["id"]: o for o in current_offers}
def offer_is_active(o):
    end = offer_end(o)
    return True if end is None else now_utc() < end
def require_offer(oid):
    o = OFFERS_BY_ID.get(oid)
    if not o:
        raise ValueError(f"unknown promo id {oid!r} (not in data/current_offers.json)")
    return o
def expand_promos(text):
    """Resolve {{promo:id}}active{{else}}expired{{/promo}} and {{promo_any:id,id}}...{{/promo_any}}."""
    if not isinstance(text, str) or "{{promo" not in text:
        return text
    def one(m):
        o = require_offer(m.group(1))
        body = m.group(2)
        if "{{else}}" in body:
            active, expired = body.split("{{else}}", 1)
        else:
            active, expired = body, ""
        return active if offer_is_active(o) else expired
    text = re.sub(r"\{\{promo:([a-z0-9-]+)\}\}(.*?)\{\{/promo\}\}", one, text, flags=re.S)
    def any_(m):
        ids = [i.strip() for i in m.group(1).split(",") if i.strip()]
        if any(offer_is_active(require_offer(i)) for i in ids):
            return m.group(2)
        return ""
    return re.sub(r"\{\{promo_any:([a-z0-9,-]+)\}\}(.*?)\{\{/promo_any\}\}", any_, text, flags=re.S)
def expand_obj(o):
    if isinstance(o, str): return expand_promos(o)
    if isinstance(o, list): return [expand_obj(x) for x in o]
    if isinstance(o, dict): return {k: expand_obj(v) for k, v in o.items()}
    return o
def current_offers_html(tool_slugs):
    """Dated vendor promo notes. Omitted once each offer's ends_at has passed. Never invent figures."""
    slugs = set(tool_slugs or [])
    blocks = []
    for o in current_offers:
        if not offer_is_active(o):
            continue
        if slugs.isdisjoint(o.get("tool_slugs") or []):
            continue
        blocks.append(f'<section>{o["body_html"]}<p class="src">Source: <a href="{e(o["source_url"])}" rel="nofollow noopener">{e(o.get("source_label") or o["source_url"])}</a> · verified {o.get("last_verified") or LC}</p></section>')
    if not blocks:
        return ""
    title = "Current offers" if len(blocks) > 1 else "Current offer"
    return f'<aside class="current-offers" aria-label="{title}"><h2>{title}</h2>{"".join(blocks)}</aside>'

def layout(path, title, desc, body, schema=None):
    nav = "".join(f'<a href="/studios/{t["slug"]}/">{t["name"]}</a>' for t in trades)
    cmp_ = next((p for p in pages if p.get("type") == "compare"), None)
    cmp_link = f'<a class="pill" href="/{cmp_["slug"]}/">Compare</a>' if cmp_ else ""
    ld = "".join(f'<script type="application/ld+json">{json.dumps(s)}</script>' for s in (schema or []))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="google-adsense-account" content="ca-pub-3331388349977417"><script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-3331388349977417" crossorigin="anonymous"></script>
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{BASE}{path}">
<meta name="theme-color" content="#0f5e4f"><link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/style.css">{og_tags(path, title, desc)}{ld}</head><body><a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap hd"><a class="logo" href="/"><svg viewBox="0 0 32 32" width="28" height="28" aria-hidden="true"><rect width="32" height="32" rx="7" fill="#0f5e4f"/><path d="M8 11h16M8 16h11M8 21h7" stroke="#fff" stroke-width="3" stroke-linecap="round"/></svg>{site['name']}</a>
<nav class="quick" aria-label="Quick"><a class="pill pri" href="/#trades">Best for my studio</a>{cmp_link}</nav></div>
<nav class="trades wrap" aria-label="Studio types">{nav}<a href="/membership-revenue-calculator/">Calculator</a><a href="/software-buying-checklist/">Checklist</a><a href="/about/">Methodology</a></nav></header>
<main id="main" class="wrap">{body}</main><footer><div class="wrap"><p><strong>{site['name']}</strong>: {e(site['tagline'])}.</p><p>Last checked: {LC}. Some links may be affiliate links; see our <a href="/disclosure/">affiliate disclosure</a>. Prices come from vendor pages and can change. <a href="/about/">Methodology</a> · <a href="/privacy/">Privacy</a> · <a href="/contact/">Contact</a></p><p class="credits">Photos from <a href="https://www.pexels.com/" rel="nofollow noopener">Pexels</a> (free license). <a href="/about/#photo-credits">Photo credits</a></p><p><a href="/contact/">Contact</a>: <a href="mailto:jacob@studiostackguide.com">jacob@studiostackguide.com</a></p><p>Run a home or field service business? See <a href="https://tradestackguide.com/">TradeStackGuide</a>.</p></div></footer><!-- Cloudflare Web Analytics --><script defer src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{{"token": "65de38c8090f4a059cfa398886fcd1dd"}}'></script><!-- End Cloudflare Web Analytics --></body></html>"""

def write(path, content):
    f = OUT/path.strip("/")/"index.html" if path != "/" else OUT/"index.html"
    f.parent.mkdir(parents=True, exist_ok=True); f.write_text(re.sub(r'(href|src)="/(?!/)', lambda m: f'{m.group(1)}="{PREFIX}/', content)); urls.append(path)

def afflink(key, text):
    a = aff[key]; rel = "nofollow noopener" if a.get("status") in ("plain", "paused") else "sponsored nofollow noopener"
    return f'<a class="cta" href="{e(a["url"])}" rel="{rel}" target="_blank">{e(text)}</a>'

def tool_cards_html(t, ts):
    # Hubs whose body already lists every tool can drop the repeated cards.
    if t.get("hide_tool_cards"):
        return "<h2 id='tools'>Side-by-side comparison</h2>"
    return f"<h2 id='tools'>Tools</h2><div class='grid tools-g'>{''.join(toolcard(x) for x in ts)}</div><h2>Side-by-side comparison</h2>"

def table(slugs):
    ts = [tools[s] for s in slugs]
    rows = [("Starting price", lambda t: t["starting_price"]), ("Pricing basis", lambda t: t["extra_user"]), ("Free trial", lambda t: t["free_trial"]),
            ("Contract", lambda t: t["contract"]), ("Belt / rank tracking", lambda t: t["belt_tracking"]), ("Attendance", lambda t: t["attendance"]),
            ("Booking", lambda t: t["online_booking"]), ("Invoicing / autopay", lambda t: t.get("autopay")), ("Parent / student portal", lambda t: t.get("parent_portal")), ("Payments / fees", lambda t: t["card_fee"]), ("Rating", lambda t: t["rating"]),
            ("Source", lambda t: " ".join(f'<a href="{s}" rel="nofollow">vendor page</a>' for s in t["sources"]))]
    rows = [(n, f) for n, f in rows if not all(f(t) in (None, "Not applicable (music lessons)") for t in ts)]  # drop rows that don't apply to any tool shown
    h = "<tr><th></th>" + "".join(f'<th><a href="/tools/{t["slug"]}/">{t["name"]}</a></th>' for t in ts) + "</tr>"
    b = "".join("<tr><th>"+n+"</th>"+"".join(f"<td>{f(t) if f(t) is not None else 'unknown'}</td>" for t in ts)+"</tr>" for n, f in rows)
    return f'<div class="tw" tabindex="0" role="region" aria-label="Comparison table (scroll sideways)"><table class="cmp">{h}{b}</table></div><p class="hint">Swipe sideways to see every tool →</p><p class="note">Prices as published (monthly no-commitment / annual where shown). "unknown" = not published. Checked {LC}.</p>'

def render(body):
    body = re.sub(r"\{\{table:([^}]+)\}\}", lambda m: table(m.group(1).split(",")), body)
    return re.sub(r"\{\{aff:([a-z0-9-]+)\|([^}]+)\}\}", lambda m: afflink(m.group(1), m.group(2)), body)

def crumbs(items):
    return {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":i+1,"name":n,"item":BASE+u} for i,(n,u) in enumerate(items)]}

def build_404():
    """Branded 404 page -> dist/404.html (served by GitHub Pages for missing URLs). Not in sitemap; noindex."""
    links = "".join(f'<li><a href="/studios/{t["slug"]}/">{t["name"]} software</a></li>' for t in trades)
    body = (f"<h1>Page not found</h1><p class='lead'>Sorry, we couldn't find that page. It may have moved or never existed.</p>"
            f"<p><a class='cta' href='/'>Go to the homepage</a></p><h2>Main sections</h2><ul>{links}"
            f"<li><a href='/about/'>Methodology</a></li><li><a href='/disclosure/'>Affiliate disclosure</a></li></ul>")
    html = layout("/404.html", f"Page not found | {site['name']}", "The page you were looking for could not be found.", body)
    html = re.sub(r'<link rel="canonical"[^>]*>', '', html).replace("</head>", '<meta name="robots" content="noindex">' + "</head>", 1)
    (OUT/"404.html").write_text(re.sub(r'(href|src)="/(?!/)', lambda m: f'{m.group(1)}="{PREFIX}/', html))

# --- 2026-11-10 audit fixes: per-page dates, Open Graph, related blocks, signup, JSON-LD offers ---
EXCLUDE_SIMILAR = {"truecoach"}  # kept off content pages (not suggested as a similar tool)
SIGNUP = '<form action="https://buttondown.com/api/emails/embed-subscribe/stackguide" method="post" class="embeddable-buttondown-form sub noprint" aria-labelledby="sub-h"><h2 id="sub-h">Get an email when prices change</h2><p>A short email when the software prices we track change. Unsubscribe anytime.</p><div class="row"><label for="bd-email" class="lbl">Email address</label><input type="email" name="email" id="bd-email" required placeholder="you@example.com" autocomplete="email"><input type="hidden" name="tag" value="studiostackguide"><button type="submit">Email me price changes</button></div></form>'
OG = {}  # path -> IMG key (filled in build())
def share_img(key):
    """IMG key for og:image / JSON-LD. Music pages without a header photo use the piano photo, not the BJJ hero."""
    return key if key in IMG else ("music" if key == "none" else "hero")
def og_tags(path, title, desc):
    k = share_img(OG.get(path, "hero")); f, w, h, alt = IMG[k][:4]
    return (f'<meta property="og:site_name" content="{e(site["name"])}"><meta property="og:type" content="{"website" if path == "/" else "article"}">'
            f'<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{BASE}{path}">'
            f'<meta property="og:image" content="{BASE}/img/{f}"><meta property="og:image:width" content="{w}"><meta property="og:image:height" content="{h}">'
            f'<meta property="og:image:alt" content="{e(alt)}"><meta name="twitter:card" content="summary_large_image">')
def fit_title(*cands, limit=60):
    for c in cands:
        if len(c) <= limit: return c
    return cands[-1]
def tool_lead(x):
    """Optional first-paragraph link from a tool page to its dedicated pricing page (tools.json "pricing_page": page slug)."""
    pp = x.get("pricing_page")
    if not pp: return ""
    tgt = next((p for p in pages if p["slug"].strip("/") == pp.strip("/")), None)
    if not tgt: return ""
    return f"<p class='lead'>{e(x.get('pricing_lead') or 'For plan-by-plan costs and fees, see')} <a href=\"/{tgt['slug'].strip('/')}/\">{e(tgt['h1'])}</a>.</p>"
def tool_title(x):
    if x.get("seo_title"): return x["seo_title"]
    yr = LC[:4]; short = x.get("short_name") or re.sub(r"\s*\([^)]*\)", "", x["name"])
    return fit_title(f"{x['name']} Pricing & Features ({yr}): Sourced Overview", f"{x['name']} Pricing & Features ({yr})",
                     f"{short} Pricing & Features ({yr}): Sourced Overview", f"{short} Pricing & Features ({yr})")
def offer(x):
    """schema.org Offer only when the vendor publishes a plain numeric starting price (never a rating)."""
    s = (x.get("starting_price") or "").strip(); seg = re.split(r"[;(]", s)[0]
    if re.match(r"^Free\b", s): return {"@type": "Offer", "price": "0", "priceCurrency": "USD", "description": s}
    m = re.match(r"^(?:From |from )?(?:USD )?([$£])(\d[\d,]*(?:\.\d+)?)", s)
    if not m or "+" in seg: return None
    return {"@type": "Offer", "price": m.group(2).replace(",", ""), "priceCurrency": "USD" if m.group(1) == "$" else "GBP", "description": s}
def first_commit(path):
    if not GIT_OK: return None
    rel = str(Path(path).resolve().relative_to(R.resolve()))
    out = _git("log", "--diff-filter=A", "--follow", "--format=%cs", "--", rel).splitlines()
    return out[-1] if out else None
# Honest per-page dates: never fall back to the site-wide last_checked for the
# "Last verified" badge or Article dateModified. Internal-link-only edits and
# {{promo}} wrappers do not bump the date.
import difflib, calendar
_MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
_MONTHS.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m})
_VERBS = r"(?:re-?checked|checked|last verified|verified|updated|as of)"
_GLUE = {"or","and","see","compare","our","the","a","an","for","plus","including","to","from","with","on","in","of","vs","versus","want","shortlist","picks","page","pages","guide","guides","tools","tool","software","also","start","here","looking","related","more","about","its","your","this","that","these","those","new","all","best","by","job","need","needs"}
_INTERNAL_HREF = re.compile(r'<a\b[^>]*href="/(?!/)', re.I)
_CONTENT_DATE_CACHE = {}

def drop_promo_wrappers(text):
    if not text or "{{promo" not in text:
        return text or ""
    def one(m):
        return m.group(1).split("{{else}}")[0]
    text = re.sub(r"\{\{promo:[^}]+\}\}(.*?)\{\{/promo\}\}", one, text, flags=re.S)
    text = re.sub(r"\{\{promo_any:[^}]+\}\}(.*?)\{\{/promo_any\}\}", lambda m: m.group(1), text, flags=re.S)
    return text

def _is_minor_glue(s):
    toks = re.findall(r"[A-Za-z0-9$%+\-]+", re.sub(r"<[^>]+>", " ", s or ""))
    return all(tok.lower() in _GLUE for tok in toks)

def _sentences(html):
    return [p.strip() for p in re.split(r"(?<=[.!])\s+|</p>|<p[^>]*>", html or "") if p.strip()]

def _see_also_sentence(s):
    if _is_minor_glue(s):
        return True
    return bool(_INTERNAL_HREF.search(s)) and not re.search(r"\$\d", s)

def _link_only_html(old, new):
    if old == new:
        return True
    old, new = drop_promo_wrappers(old), drop_promo_wrappers(new)
    if old == new:
        return True
    changed = (set(_sentences(old)) ^ set(_sentences(new)))
    return bool(changed) and all(_see_also_sentence(s) for s in changed)

def _link_only_obj(old, new):
    if old == new:
        return True
    if type(old) is not type(new):
        return False
    if isinstance(old, list):
        return len(old) == len(new) and all(_link_only_obj(a, b) for a, b in zip(old, new))
    if isinstance(old, dict):
        old = {k: v for k, v in old.items() if k not in ("last_verified", "verified")}
        new = {k: v for k, v in new.items() if k not in ("last_verified", "verified")}
        if set(old) != set(new):
            return False
        for k in old:
            if old[k] == new[k]:
                continue
            if k in ("last_verified","verified","title","h1","seo_title","seo_h1","keyword","type","tools","trades","name","starting_price","plans","sources","slug"):
                return False
            if k == "faq":
                if not _link_only_obj(old[k], new[k]):
                    return False
                continue
            if isinstance(old[k], str) and isinstance(new[k], str):
                if not _link_only_html(old[k], new[k]):
                    return False
            elif not _link_only_obj(old[k], new[k]):
                return False
        return True
    if isinstance(old, str) and isinstance(new, str):
        return _link_only_html(old, new)
    return False

def content_commit_date(path):
    """Latest commit that changed this file's content, skipping internal-link-only edits."""
    if not GIT_OK:
        return None
    rel = str(Path(path).resolve().relative_to(R.resolve()))
    if rel in _CONTENT_DATE_CACHE:
        return _CONTENT_DATE_CACHE[rel]
    log = _git("log", "--format=%H %cs", "--", rel)
    result = None
    if log:
        rows = [ln.split(" ", 1) for ln in log.splitlines() if ln]
        for sha, day in rows:
            new, old = _git("show", f"{sha}:{rel}"), _git("show", f"{sha}^:{rel}")
            if not old:
                result = day
                break
            try:
                if not _link_only_obj(json.loads(old), json.loads(new)):
                    result = day
                    break
            except Exception:
                result = day
                break
        else:
            result = rows[-1][1] if rows else None
    _CONTENT_DATE_CACHE[rel] = result
    return result

def extract_verification_dates(text):
    """ISO or month-name dates tied to checked/verified/updated language. Never invent."""
    if not text:
        return []
    found = []
    for m in re.finditer(rf"{_VERBS}\b(?:[^0-9<]{{0,60}}?)(20\d{{2}}-\d{{2}}-\d{{2}})(?:\s*(?:to|through|–|-|and)\s*(20\d{{2}}-\d{{2}}-\d{{2}}))?", text, flags=re.I):
        found.append(m.group(2) or m.group(1))
    for m in re.finditer(
        rf"{_VERBS}\b(?:[^A-Za-z0-9<]{{0,60}}?)(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d{{2}})"
        r"(?:\s*(?:to|through|–|-|and)\s*(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d{{2}}))?",
        text, flags=re.I):
        mon = _MONTHS.get((m.group(4) or m.group(1)).lower())
        day, year = (m.group(5), m.group(6)) if m.group(4) else (m.group(2), m.group(3))
        if mon:
            found.append(f"{int(year):04d}-{mon:02d}-{int(day):02d}")
    for m in re.finditer(
        r"between\s+(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+(\d{1,2})(?:st|nd|rd|th)?"
        r"\s+and\s+(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})",
        text, flags=re.I):
        mon = _MONTHS.get(m.group(3).lower())
        if mon:
            found.append(f"{int(m.group(5)):04d}-{mon:02d}-{int(m.group(4)):02d}")
    return [d for d in found if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", d)]

def page_verified_date(p, pf=None):
    """This page's verification / last content-change date. Never the site-wide last_checked."""
    cands = [d for d in [p.get("last_verified"), p.get("verified")] if d]
    faq = p.get("faq") or []
    faq_text = " ".join(f"{q} {a}" for q, a in faq) if faq else ""
    cands.extend(extract_verification_dates(f"{p.get('body','')} {faq_text}"))
    if pf is not None:
        d = content_commit_date(pf)
        if d:
            cands.append(d)
    return max(cands) if cands else None

def with_offers_after_intro(body_html, offers_html):
    """Render offer notes below the intro (content before the first h2), not above it."""
    if not offers_html:
        return body_html
    m = re.search(r"<h2\b", body_html or "", flags=re.I)
    if not m:
        return f"{body_html}{offers_html}"
    return f"{body_html[:m.start()]}{offers_html}{body_html[m.start():]}"


def page_date(p, pf=None):
    return page_verified_date(p, pf)
REL_TYPES = {"compare", "vs", "alternatives", "pricing"}
def related(p, k=4):
    mine = set(p.get("tools", [])) - EXCLUDE_SIMILAR
    if not mine: return ""
    sc = []
    for q in pages:
        if q is p: continue
        sh = mine & set(q.get("tools", []))
        if not sh: continue
        s = 2 * len(sh) + (3 if q.get("type") in REL_TYPES else 0) + (2 if f'/{q["slug"]}/' not in p.get("body", "") else 0)
        sc.append((-s, q["slug"], q))
    if not sc: return ""
    li = "".join(f'<li><a href="/{q["slug"]}/">{e(q["h1"])}</a></li>' for _, _, q in sorted(sc)[:k])
    return f"<section class='related'><h2>Related comparisons</h2><ul>{li}</ul></section>"
def similar(x, k=4):
    from collections import Counter
    tr = set(x.get("trades", [])); co = Counter()
    for q in pages:
        if x["slug"] in q.get("tools", []): co.update(q["tools"])
    sc = []
    for y in tools.values():
        if y["slug"] == x["slug"] or y["slug"] in EXCLUDE_SIMILAR: continue
        s = 2 * len(tr & set(y.get("trades", []))) + co[y["slug"]]
        if s > 0: sc.append((-s, y["name"], y))
    if not sc: return ""
    li = "".join(f'<li><a href="/tools/{y["slug"]}/">{y["name"]}</a>: {e(y.get("starting_price", "unknown"))} <span class="note">(verified {y.get("last_verified") or LC})</span></li>' for _, _, y in sorted(sc)[:k])
    return f"<section class='related'><h2>Similar tools</h2><ul>{li}</ul></section>"

def build():
    global tools, pages, trades
    trades = [expand_obj(t) for t in json.loads((D/"trades.json").read_text())]
    tools = {t["slug"]: expand_obj(t) for t in json.loads((D/"tools.json").read_text())}
    pages = [expand_obj(json.loads(pf.read_text())) for pf in PAGE_FILES]
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir(); shutil.copy(R/"static/style.css", OUT/"style.css"); shutil.copy(R/"static/favicon.svg", OUT/"favicon.svg"); shutil.copy(R/"static/ads.txt", OUT/"ads.txt"); shutil.copytree(R/"static/img", OUT/"img")
    _k=(R/"static/indexnow-key.txt").read_text().strip(); (OUT/f"{_k}.txt").write_text(_k)
    OG.update({pth: k for pth, _, k in page_targets()}); OG.update({f'/studios/{t["slug"]}/': t['key'] for t in trades if t['key'] in IMG})
    # home
    cards = "".join(f'<li><a class="card trade" href="/studios/{t["slug"]}/">{icon(t["key"])}<span>{t["name"]} software</span></a></li>' for t in trades)
    arts = "".join(f'<li><a class="card guide" href="/{p["slug"]}/"><span class="tag">{e(p.get("type","guide")).title()}</span>{e(p["h1"])}</a></li>' for p in pages)
    tcards = "".join(toolcard(x) for x in tools.values())
    write("/", layout("/", f"{site['name']}: Martial Arts & Studio Software Compared",
        "Sourced comparisons of billing, attendance, belt tracking and booking software for dojos, BJJ gyms, karate, dance and yoga studios.",
        f"<section class='hero'><div class='banner'>{pic('hero','banner-img',lazy=False)}<div class='banner-txt'><h1>Find the right software for your dojo or studio</h1><p class='lead'>{site['tagline']}. Every price links to its source. If a number isn't public, we say unknown.</p></div></div><ul class='grid trades-g' id='trades' aria-label='Choose your studio type'>{cards}</ul>{trustbar(min((x['last_verified'] for x in tools.values() if x.get('last_verified')), default=None))}</section><h2>Tools we track</h2><div class='grid tools-g'>{tcards}</div>{SIGNUP}<h2>Guides and comparisons</h2><ul class='grid guides-g'>{arts}</ul>",
        [{"@context":"https://schema.org","@type":"WebSite","name":site["name"],"url":BASE+"/"}]))
    # about
    about_bio_html = (f'<h2 id="who">Who runs this site</h2>{site["about_bio_html"]}' if site.get("about_bio_html") else "")  # set about_bio_html in data/site.json once the bio is ready
    write("/about/", layout("/about/", "About StudioStackGuide and how we verify prices", "How StudioStackGuide collects pricing and feature data, how often it's checked, and how we make money (affiliate disclosure).",
        f"""<h1>About StudioStackGuide and how we verify prices</h1><p class='lead'>StudioStackGuide compares the software that martial arts schools and small studios use for memberships, billing, attendance and class booking. Every price links to its source, and when a vendor doesn't publish a number we say <em>unknown</em>.</p>
<h2 id="coverage">What this site covers</h2><p>{len(tools)} software tools for martial arts schools, BJJ and MMA gyms, dance studios, yoga studios and music lesson studios. Each tool has its own page with plans, prices, trial, contract terms, add-ons and what it says about belt or rank tracking, attendance, online booking and payments. Around those sit best-of guides by studio type, side-by-side comparisons, alternatives lists, feature guides, a <a href="/membership-revenue-calculator/">membership revenue calculator</a> and a <a href="/software-buying-checklist/">software buying checklist</a>. Studio software is often priced by active members or students, so where a vendor publishes tiers we show the monthly and yearly cost at common school and studio sizes, with the math.</p>
{about_bio_html}<h2 id="pricing">How we verify prices</h2><ul>
<li><strong>Vendor pages only.</strong> We use information published on each vendor's own public pricing and feature pages. Every tool page lists its source links, so you can check any number yourself.</li>
<li><strong>Last-verified dates.</strong> Pages show the date we last compared them against the vendor's pages (site-wide check currently {LC}). We re-check on a rolling basis and at least quarterly.</li>
<li><strong>Unknown means unknown.</strong> If a vendor doesn't publish a price, a limit or a feature, we write <em>unknown</em> rather than guess. We don't invent ratings, review scores or prices.</li>
<li><strong>What a price includes.</strong> Prices are as published, and usually exclude tax, add-ons and card processing unless the page says otherwise. Promotions change often, so confirm on the vendor's site before you buy.</li>
<li><strong>What we don't do.</strong> Our comparisons are based on what vendors publish, not on hands-on testing.</li></ul>
<h2 id="disclosure">How affiliate links and ads work</h2><p>Some links to software vendors are affiliate or referral links. If you sign up through one, we may earn a commission at no extra cost to you, and those links are marked <code>rel="sponsored"</code> in the page code. Commissions never affect the data we publish or our rankings, and we list tools whether or not they have an affiliate program. Full details are on the <a href="/disclosure/">affiliate disclosure</a> page.</p><p>Some pages show ads from Google AdSense. We don't choose the individual ads, and ads don't change our rankings or the data we publish. How ads, analytics and the newsletter handle data is in our <a href="/privacy/">privacy policy</a>.</p>
<h2 id="errors">Spotted a mistake?</h2><p>If a price, limit or feature looks wrong or out of date, tell us on the <a href="/contact/">contact page</a>. Include the page address and, if you can, a link to the vendor page that shows the correct number. We check the vendor's page and correct ours.</p>
<h2 id="contact">Contact</h2><p>Questions, corrections or pricing updates: see the <a href="/contact/">contact page</a> or email <a href="mailto:jacob@studiostackguide.com">jacob@studiostackguide.com</a>.</p><h2 id="elsewhere">Find us elsewhere</h2><p>StudioStackGuide is also listed on <a href="https://www.indiehackers.com/product/studiostackguide" rel="me noopener">Indie Hackers</a> and <a href="https://www.crunchbase.com/organization/studiostackguide" rel="me noopener">Crunchbase</a>.</p><script type="application/ld+json">{json.dumps({"@context":"https://schema.org","@type":"Organization","name":"StudioStackGuide","url":"https://studiostackguide.com/","email":"jacob@studiostackguide.com","founder":{"@type":"Person","name":"Jacob"},"sameAs":["https://www.indiehackers.com/product/studiostackguide","https://www.crunchbase.com/organization/studiostackguide"]}, separators=(",", ":"))}</script><h2 id="photo-credits">Photo credits</h2><p>Photos are from Pexels under the Pexels license (free for commercial use, attribution not required). We credit the photographers anyway:</p>"""+credits_html()+"""""", [{"@context":"https://schema.org","@type":"Person","name":"Jacob"}]))
    # contact
    corr = "mailto:jacob@studiostackguide.com?subject=" + quote("Correction: price or feature") + "&body=" + quote("Page address:\nWhat looks wrong:\nLink to the vendor page showing the right number:\n")
    write("/contact/", layout("/contact/", f"Contact | {site['name']}", "How to reach StudioStackGuide: report a price correction, or send a vendor update by email.",
        f"""<h1>Contact StudioStackGuide</h1><p class='lead'>The best way to reach us is email. Replies usually come within a few business days, though it's a small site and sometimes takes longer.</p>
<p><a class="cta" href="mailto:jacob@studiostackguide.com">Email jacob@studiostackguide.com</a></p>
<h2>What to write to us about</h2>
<h3>A price or feature looks wrong</h3><p>Send the page address and the number you see. If you can, include a link to the vendor's pricing page that shows the right one. We check the vendor's page and correct ours. If a vendor doesn't publish a number, we show <em>unknown</em> rather than guess. <a href="{corr}">Start a correction email</a>.</p>
<h3>You work for a software vendor</h3><p>If a plan, price or feature on StudioStackGuide is out of date, send a link to the public page that shows the current details. We only use information vendors publish publicly. Affiliate links and ads don't change our rankings or published data; see the <a href="/disclosure/">affiliate disclosure</a>.</p>
<h3>Questions about the site</h3><p>Anything about how we compare tools or verify prices is covered on the <a href="/about/">about and methodology</a> page. If something is still unclear, email us.</p>
<h2>What we can't help with</h2><p>We don't run any of the software we cover, so we can't fix account, billing or support problems. Please contact the vendor for those. Please don't email passwords or payment details.</p>
<h2>No contact form</h2><p>This page has no form. The email links open your own email app, and nothing you type here is sent to us until you send the email yourself.</p>""", [crumbs([("Home","/"),("Contact","/contact/")])]))
    # disclosure
    write("/disclosure/", layout("/disclosure/", f"Affiliate Disclosure | {site['name']}", "How StudioStackGuide may earn money from links and why it doesn't change our rankings or published data.",
        f"""<h1>Affiliate disclosure</h1><p class='lead'>We may earn a commission if you buy through some links on this site, at no extra cost to you. It doesn't change our rankings.</p>
<h2>How it works</h2><p>Some links to software vendors may be affiliate or referral links. If you click one and later sign up or buy, the vendor may pay us a commission. Not every link is an affiliate link, and many tools we cover have no affiliate program with us at all. Links that are affiliate links are marked <code>rel="sponsored"</code> in the page code.</p>
<h2>What it doesn't change</h2><p>Commissions never affect our rankings, the prices and features we publish, or which tools we include. We list tools whether or not they have an affiliate program, and every price links to the vendor's own source page. See our <a href="/about/">methodology</a>.</p>
<h2>Advertising</h2><p>Some pages show ads served by Google AdSense. We don't choose the individual ads, advertisers can't pay to change our rankings or data, and ads are labeled by Google. See our <a href="/privacy/">privacy policy</a> for how ad cookies work and how to opt out.</p>
<h2>Questions</h2><p>Email <a href="mailto:jacob@studiostackguide.com">jacob@studiostackguide.com</a>. Last updated {LC}.</p>"""))
    # privacy
    write("/privacy/", layout("/privacy/", f"Privacy Policy | {site['name']}", "What StudioStackGuide collects (very little), the analytics, ads and newsletter services it uses, cookies, and how to opt out.",
        f"""<h1>Privacy policy</h1><p class='lead'>{site['name']} has no accounts or logins and doesn't sell personal information. This page explains the few services that can process data when you visit.</p>
<h2>Analytics</h2><p>We use <a href="https://www.cloudflare.com/web-analytics/" rel="nofollow noopener">Cloudflare Web Analytics</a> to count page views and measure page load speed. Cloudflare says it collects the minimum needed to show site performance and doesn't track individual visitors across websites (<a href="https://developers.cloudflare.com/web-analytics/data-metrics/data-origin-and-collection/" rel="nofollow noopener">Cloudflare docs</a>).</p>
<h2>Advertising and cookies</h2><p>Some pages show ads from Google AdSense. Third-party vendors, including Google, use cookies to serve ads based on your prior visits to this website or other websites. Google's use of advertising cookies enables it and its partners to serve ads to you based on your visits to this and other sites. You can opt out of personalized advertising in <a href="https://adssettings.google.com/" rel="nofollow noopener">Google Ads Settings</a>, or opt out of some third-party vendors' use of cookies for personalized advertising at <a href="https://www.aboutads.info/choices/" rel="nofollow noopener">aboutads.info</a>. Google explains how it uses data from sites that show its ads at <a href="https://policies.google.com/technologies/partner-sites" rel="nofollow noopener">policies.google.com/technologies/partner-sites</a>.</p>
<h2>Newsletter</h2><p>If you sign up for updates, your email address is stored by our email provider, <a href="https://buttondown.com/legal/privacy" rel="nofollow noopener">Buttondown</a>, and used only to send occasional emails about software price changes. Every email has an unsubscribe link, or email us and we'll remove you.</p>
<h2>Affiliate links</h2><p>Some links to software vendors are affiliate links (see our <a href="/disclosure/">affiliate disclosure</a>). If you click one, the vendor or its affiliate network may set its own cookies on its site to credit the referral. Their privacy policies apply there.</p>
<h2>Calculator</h2><p>The <a href="/membership-revenue-calculator/">membership revenue calculator</a> runs entirely in your browser. Nothing you type into it is sent to us or saved.</p>
<h2>Hosting</h2><p>The site is hosted on GitHub Pages. GitHub says it logs visitors' IP addresses for security purposes (<a href="https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages#data-collection" rel="nofollow noopener">GitHub docs</a>).</p>
<h2>Contact</h2><p>Questions or removal requests: <a href="mailto:jacob@studiostackguide.com">jacob@studiostackguide.com</a> or the <a href="/contact/">contact page</a>. Last updated 2026-12-03.</p>"""))
    # trades
    for t in trades:
        ts = [x for x in tools.values() if t["key"] in x["trades"]]
        rel = "".join(f'<li><a href="/{p["slug"]}/">{e(p["h1"])}</a></li>' for p in pages if t["key"] in p["trades"])
        li = "".join(f'<li><a href="/tools/{x["slug"]}/">{x["name"]}</a>: from {x["plans"][0]["monthly_no_commit"]}</li>' for x in ts)
        path = f"/studios/{t['slug']}/"
        lm(path, gitdate(D/"trades.json"), *[x.get("last_verified") for x in ts])
        write(path, layout(path, (t["seo_title"].replace("{n}", str(len(ts))) if t.get("seo_title") else fit_title(f"{t['name']} Software: Tools, Prices & Comparisons ({LC[:4]})", f"{t['name']} Software: {len(ts)} Tools Compared ({LC[:4]})")),
            (t["seo_description"].replace("{n}", str(len(ts))) if t.get("seo_description") else None) or fit_desc(f"{t['name']} software compared: ", [x['name'] for x in ts], f"Sourced prices and trials, checked {LC}."),
            f"{pic(t['key'])}<div class='ph'>{icon(t['key'],'ic big')}<h1>{e(t.get('h1','').replace('{n}', str(len(ts))) or t['name']+' software')}</h1></div><p class='lead'>{t['intro']}{(' '+t['lead_html']) if t.get('lead_html') else ''}</p>{trustbar(t.get('last_verified') or min((x['last_verified'] for x in ts if x.get('last_verified')), default=None))}{current_offers_html([x['slug'] for x in ts])}{t.get('body_html','')}{tool_cards_html(t, ts)}{table([x['slug'] for x in ts])}<ul class='sr'>{li}</ul>" + (f"<h2>Guides</h2><ul>{rel}</ul>" if rel else "") + SIGNUP + ("<h2 id='faq'>FAQ</h2>" + "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q,a in t["faq"]) if t.get("faq") else ""),
            [crumbs([("Home","/"),(t["name"],path)])] + ([{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in t["faq"]]}] if t.get("faq") else [])))
    PIMG = {slug: k for _, slug, k in page_targets()}
    # tools
    for x in tools.values():
        path = f"/tools/{x['slug']}/"; lm(path, x.get("last_verified"))
        plans = "".join(f"<tr><td>{p['name']}</td><td>{p['users']}</td><td>{p['monthly_no_commit']}</td><td>{p['annual']}</td></tr>" for p in x["plans"])
        key = x["slug"] if x["slug"] in aff else x["slug"].replace("-","")
        cta = afflink(key, f"Visit {x['name']}") if key in aff else ""
        write(path, layout(path, tool_title(x), x.get("seo_description") or f"{x['name']} plans, prices, trial and key features from the vendor's public pricing page, last checked {LC}.",
            f"{pic(PIMG['tools/'+x['slug']])}<h1>{e(x.get('seo_h1') or x['name']+': pricing and features')}</h1>{trustbar(x.get('last_verified'))}{tool_lead(x)}<div class='summary card'><p class='bf'><span class='lbl'>Best for</span> {e(x.get('best_for','unknown'))}</p><p class='price'><span class='lbl'>Starting price</span> {e(x.get('starting_price','unknown'))}</p>{proscons(x)}<div class='actions'>{cta}</div></div>{current_offers_html([x['slug']])}<h2>Plans</h2><div class='tw' tabindex='0' role='region' aria-label='Plans table'><table><tr><th>Plan</th><th>Users</th><th>Monthly</th><th>Annual</th></tr>{plans}</table></div>"+(f"<h2>Price by active members</h2>{x['tiers_html']}" if x.get('tiers_html') else "")+x.get('body_html','')+(f"<h2>Who it's for</h2>{x['who_html']}" if x.get('who_html') else "")+(f"<h2>How it compares</h2>{x['compare_html']}" if x.get('compare_html') else "")+f"<h2>Key facts</h2><ul class='facts'><li>Trial: {x['free_trial']}</li><li>Contract: {x['contract']}</li><li>Pricing basis: {x['extra_user']}</li>"+(f"<li>Add-ons: {e(x['add_ons'])}</li>" if x.get('add_ons') else "")+f"<li>Belt/rank tracking: {x['belt_tracking']}</li><li>Attendance: {x['attendance']}</li><li>Booking: {x['online_booking']}</li><li>Last verified: {x['last_verified']}</li><li>Payments: {x['card_fee']}</li><li>Rating: {x['rating']}</li></ul><p>Sources: "+" ".join(f'<a href="{s}" rel="nofollow">{s}</a>' for s in x['sources'])+"</p>"+SIGNUP+(("<h2>Guides featuring "+x['name']+"</h2><ul>"+"".join(f'<li><a href="/{p["slug"]}/">{e(p["h1"])}</a></li>' for p in pages if x['slug'] in p.get('tools',[]))+"</ul>") if any(x['slug'] in p.get('tools',[]) for p in pages) else "")+("<h2 id='faq'>FAQ</h2>" + "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q,a in x["faq"]) if x.get("faq") else "")+similar(x)+f"<div class='actions'>{cta}</div>",
            [crumbs([("Home","/"),(x["name"],path)]),{**{"@context":"https://schema.org","@type":"SoftwareApplication","name":x["name"],"applicationCategory":"BusinessApplication","url":x["website"]}, **({"offers": offer(x)} if offer(x) else {})}] + ([{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in x["faq"]]}] if x.get("faq") else [])))
    # articles
    for pf, p in zip(PAGE_FILES, pages):
        path = f"/{p['slug']}/"; vd = page_verified_date(p, pf); lm(path, gitdate(pf), vd)
        faq = "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q,a in p.get("faq",[]))
        sch = [crumbs([("Home","/"),(p["h1"],path)]),{"@context":"https://schema.org","@type":"Article","headline":p["h1"],"dateModified":vd or first_commit(pf) or TODAY,"datePublished":first_commit(pf) or TODAY,"image":f"{BASE}/img/{IMG[share_img(PIMG[p['slug']])][0]}","author":{"@type":"Organization","name":site["name"]},"publisher":{"@type":"Organization","name":site["name"],"url":BASE+"/"}}]
        if p.get("faq"): sch.append({"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in p["faq"]]})
        write(path, layout(path, p["title"], p["description"], f"{pic(PIMG[p['slug']])}<h1>{e(p['h1'])}</h1>{trustbar(vd)}{with_offers_after_intro(render(p['body']), current_offers_html(p.get('tools') or []))}" + ("" if "buttondown" in json.dumps(p) else SIGNUP) + related(p) + (f"<h2 id='faq'>FAQ</h2>{faq}" if faq else ""), sch))
    build_404()
    shutil.copytree(R/"static/.well-known", OUT/".well-known"); (OUT/".nojekyll").write_text("")
    (OUT/"sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{BASE}{u}</loc><lastmod>{LASTMOD.get(u) or (max(LASTMOD.values()) if u == '/' and LASTMOD else LC)}</lastmod></url>" for u in urls) + "</urlset>\n")
    (OUT/"CNAME").write_text(urlparse(BASE).netloc + "\n")
    (OUT/"robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    print(f"Built {len(urls)} pages -> {OUT}")
if __name__ == "__main__": build()
