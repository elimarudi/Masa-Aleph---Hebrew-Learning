"""Build the static website into dist/.

    python tools/build.py            # build
    python tools/build.py --serve    # build, then preview at http://localhost:8000

Reads site.json and every parashot/<slug>/parasha.json. Standard library only.
"""

import argparse
import datetime as dt
import hashlib
import html
import json
import mimetypes
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import torah  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def e(value) -> str:
    return html.escape(str(value or ""), quote=True)


def nice_date(iso: str, weekday=False) -> str:
    try:
        d = dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    s = f"{d:%B} {d.day}, {d.year}"
    return f"{d:%A}, {s}" if weekday else s


def short_date(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    return f"{d:%b} {d.day}, {d.year}"


def file_hash(*paths) -> str:
    h = hashlib.sha1()
    for p in paths:
        h.update(Path(p).read_bytes())
    return h.hexdigest()[:10]


# ------------------------------------------------------------------ data

def load_site(site_url=None):
    cfg = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
    url = site_url or os.environ.get("SITE_URL") or cfg.get("siteUrl") or ""
    if url and not url.endswith("/"):
        url += "/"
    cfg["siteUrl"] = url
    cfg["basePath"] = urlparse(url).path or "/" if url else "/"
    return cfg


def load_parashot():
    items = []
    for f in sorted((ROOT / "parashot").glob("*/parasha.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        p["slug"] = f.parent.name
        if not (f.parent / "slides").is_dir():
            print(f"! skipping {p['slug']}: no slides folder")
            continue
        items.append(p)
    return items


def torah_sort_key(p):
    return (torah.book_order(p.get("book") or ""), p.get("order", 999), p.get("date", ""))


# ------------------------------------------------------------------ fragments

BRAND_MARK = (
    '<svg class="brand-mark" viewBox="0 0 12 12" aria-hidden="true">'
    '<rect x="0" y="8" width="4" height="4" fill="#ee7236"/>'
    '<rect x="4" y="4" width="4" height="8" fill="#ffc447"/>'
    '<rect x="8" y="0" width="4" height="12" fill="#0aa4a0"/></svg>'
)

ICON_PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.2-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z"/></svg>'
ICON_BOOK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5a2.5 2.5 0 0 0 0 5H20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M8 7h8" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'
ICON_SHARE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12M7.5 7.5 12 3l4.5 4.5M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
ICON_RESUME = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4h4" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
ICON_GRID = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>'


def head(site, title, description, r, image=None, url_path="", extra=""):
    abs_url = site["siteUrl"] + url_path if site["siteUrl"] else ""
    img = ""
    if image:
        img_url = (site["siteUrl"] + image) if site["siteUrl"] else (r + image)
        img = (f'<meta property="og:image" content="{e(img_url)}">\n'
               f'<meta property="og:image:width" content="1200">\n'
               f'<meta property="og:image:height" content="675">\n'
               f'<meta name="twitter:card" content="summary_large_image">\n')
    canonical = (f'<link rel="canonical" href="{e(abs_url)}">\n<meta property="og:url" content="{e(abs_url)}">\n'
                 if abs_url else "")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<meta name="theme-color" content="#0b1730">
<link rel="icon" href="{r}assets/favicon.svg" type="image/svg+xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(site['name'])}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
{img}{canonical}<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Frank+Ruhl+Libre:wght@500;700;900&family=Nunito:ital,wght@0,400;0,600;0,700;0,800;0,900;1,400&display=swap">
<link rel="stylesheet" href="{r}assets/styles.css?v={site['assetVersion']}">
{extra}</head>
"""


def topbar(site, r, back=False):
    nav = (f'<a class="topbar-link" href="{r}#library">All stories</a>' if not back else
           f'<a class="topbar-link" href="{r}">&larr; This week</a>'
           f'<a class="topbar-link topbar-link--hide-sm" href="{r}#library">All stories</a>')
    return f"""<header class="topbar">
  <a class="brand" href="{r}">{BRAND_MARK}<span>{e(site['name'])}</span></a>
  <nav class="topbar-nav">{nav}</nav>
</header>
"""


def footer(site, r):
    return f"""<footer class="footer">
  <div class="footer-inner">
    <a class="brand brand--small" href="{r}">{BRAND_MARK}<span>{e(site['name'])}</span></a>
    <p>A new story every week. <span lang="he" dir="rtl">שַׁבָּת שָׁלוֹם</span> &middot; Shabbat Shalom!</p>
  </div>
</footer>
"""


def deck_json(parashot, r, site):
    decks = {}
    for p in parashot:
        decks[p["slug"]] = {
            "name": p.get("name", ""),
            "title": p.get("title", ""),
            "base": f"{r}parashot/{p['slug']}/",
            "page": f"{r}{p['slug']}/",
            "url": (site["siteUrl"] + p["slug"] + "/") if site["siteUrl"] else "",
            "count": p["slides"],
            "alts": [t[:220] for t in p.get("slideText", [])],
            "next": (p.get("next") or {}).get("name", ""),
        }
    data = json.dumps(decks, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/json" id="decks">{data}</script>\n'


def scripts(site, r):
    return f'<script src="{r}assets/app.js?v={site["assetVersion"]}" defer></script>\n'


def hebrew(p, cls):
    return f'<p class="{cls}" lang="he" dir="rtl">{e(p["hebrew"])}</p>' if p.get("hebrew") else ""


def storybook_href(p, r):
    sb = p.get("storybook")
    return f"{r}parashot/{p['slug']}/{sb['file']}" if sb else ""


def hero(p, r, home=False):
    slug = p["slug"]
    sb = p.get("storybook")
    date = p.get("date", "")
    eyebrow = (f'<p class="eyebrow" data-shabbat="{e(date)}"><span class="eyebrow-when">Shabbat</span>'
               f'<span class="dot"></span><time datetime="{e(date)}">{e(nice_date(date))}</time></p>') if date else ""
    summary = f'<p class="hero-summary">{e(p["summary"])}</p>' if p.get("summary") else ""
    actions = [f'<button class="btn btn-gold btn-lg" type="button" data-present="{slug}" data-fullscreen>'
               f'{ICON_PLAY}<span>Present full screen</span></button>']
    if home:
        actions.append(f'<a class="btn btn-ghost" href="{r}{slug}/">{ICON_GRID}<span>All {p["slides"]} slides</span></a>')
    else:
        actions.append(f'<button class="btn btn-ghost" type="button" data-resume="{slug}" hidden>'
                       f'{ICON_RESUME}<span>Continue from slide <b data-resume-n></b></span></button>')
    if sb:
        actions.append(f'<a class="btn btn-ghost" href="{storybook_href(p, r)}" target="_blank" rel="noopener">'
                       f'{ICON_BOOK}<span>Storybook PDF</span></a>')
    if not home:
        actions.append(f'<button class="btn btn-ghost btn-icon" type="button" data-share="{slug}" aria-label="Share">'
                       f'{ICON_SHARE}<span>Share</span></button>')
    meta = " · ".join(x for x in [f'{p["slides"]} slides', p.get("verses", "")] if x)
    heading = "h1"
    thumbs = r + f"parashot/{slug}/thumbs/"
    back1 = f'<img class="deck-card deck-card--1" src="{thumbs}002.webp" alt="" loading="lazy">' if p["slides"] > 1 else ""
    back2 = f'<img class="deck-card deck-card--2" src="{thumbs}003.webp" alt="" loading="lazy">' if p["slides"] > 2 else ""
    w, h = (p.get("slideSize") or [1600, 900])
    return f"""<section class="hero">
  <div class="sky" aria-hidden="true"><i class="glow"></i><i class="twinkle t1"></i><i class="twinkle t2"></i><i class="twinkle t3"></i></div>
  <div class="hero-inner">
    <div class="hero-copy">
      {eyebrow}
      {hebrew(p, "hero-hebrew")}
      <p class="hero-name">Parashat {e(p.get("name"))}</p>
      <{heading} class="hero-title">{e(p.get("title"))}</{heading}>
      {summary}
      <div class="hero-actions">{"".join(actions)}</div>
      <p class="hero-meta">{e(meta)}</p>
    </div>
    <button class="hero-deck" type="button" data-present="{slug}" data-fullscreen aria-label="Present {e(p.get('title'))} full screen">
      {back2}{back1}
      <img class="deck-card deck-card--top" src="{r}parashot/{slug}/cover.jpg" width="{w}" height="{h}" alt="{e(p.get('title'))}">
      <span class="deck-play">{ICON_PLAY}</span>
    </button>
  </div>
</section>
"""


def up_next(p, by_order, r):
    nxt = p.get("next")
    if not nxt or not (nxt.get("name") or nxt.get("teaser")):
        return ""
    found = torah.lookup(nxt.get("name", ""))
    target = by_order.get(found["order"]) if found else None
    he = f'<span class="up-next-he" lang="he" dir="rtl">{e(found["hebrew"])}</span>' if found else ""
    link = (f'<a class="up-next-link" href="{r}{target["slug"]}/">Open it &rarr;</a>' if target else
            '<span class="up-next-soon">Coming soon</span>')
    teaser = f'<p class="up-next-teaser">{e(nxt.get("teaser"))}</p>' if nxt.get("teaser") else ""
    return f"""<aside class="up-next">
  <div class="up-next-inner">
    <p class="up-next-label">Next Friday</p>
    <div class="up-next-body">
      <p class="up-next-name"><strong>{e(nxt.get("name"))}</strong>{he}</p>
      {teaser}
    </div>
    {link}
  </div>
</aside>
"""


def card(p, r, featured_slug):
    badge = '<span class="card-badge">This week</span>' if p["slug"] == featured_slug else ""
    date = short_date(p.get("date", ""))
    meta = " · ".join(x for x in [date, f'{p["slides"]} slides'] if x)
    w, h = (p.get("slideSize") or [1600, 900])
    return f"""<li>
  <a class="card" href="{r}{p["slug"]}/">
    <span class="card-media"><img src="{r}parashot/{p["slug"]}/thumbs/001.webp" width="400" height="{round(400 * h / w)}" alt="" loading="lazy">{badge}</span>
    <span class="card-body">
      <span class="card-top"><span class="card-name">{e(p.get("name"))}</span>{f'<span class="card-hebrew" lang="he" dir="rtl">{e(p["hebrew"])}</span>' if p.get("hebrew") else ""}</span>
      <span class="card-title">{e(p.get("title"))}</span>
      <span class="card-meta">{e(meta)}</span>
    </span>
  </a>
</li>"""


def library(parashot, r, featured_slug):
    groups = {}
    for p in sorted(parashot, key=torah_sort_key):
        groups.setdefault(p.get("book") or "More stories", []).append(p)
    out = []
    for book, items in groups.items():
        he = torah.book_hebrew(book)
        he_html = f'<span class="book-he" lang="he" dir="rtl">{e(he)}</span>' if he else ""
        count = f'{len(items)} {"story" if len(items) == 1 else "stories"}'
        out.append(f"""<div class="book">
  <h3 class="book-title"><span class="book-name">{"Book of " + e(book) if he else e(book)}</span>{he_html}<span class="book-count">{count}</span></h3>
  <ol class="cards">{"".join(card(p, r, featured_slug) for p in items)}</ol>
</div>""")
    return "\n".join(out)


HOW_TO = f"""<section class="ways">
  <div class="ways-inner">
    <div class="way">
      <span class="way-num">1</span>
      <h3>Present it</h3>
      <p>Press <b>Present full screen</b> on a laptop or TV. Arrow keys, a clicker or a tap move the story along.</p>
    </div>
    <div class="way">
      <span class="way-num">2</span>
      <h3>Read along</h3>
      <p>On a phone or tablet, swipe through the slides together on the couch.</p>
    </div>
    <div class="way">
      <span class="way-num">3</span>
      <h3>Print the storybook</h3>
      <p>Each week has a printable storybook, with questions at the end, for the Shabbat table.</p>
    </div>
  </div>
</section>
"""


# ------------------------------------------------------------------ pages

def page_home(site, parashot, featured, by_order):
    r = ""
    title = f"{site['name']}: Parashat {featured['name']}" if featured else site["name"]
    desc = (f"Parashat {featured['name']}: {featured['title']}. " if featured else "") + site["description"]
    body = [topbar(site, r)]
    if featured:
        body.append(hero(featured, r, home=True))
        body.append(up_next(featured, by_order, r))
    else:
        body.append(f'<section class="hero hero--empty"><div class="hero-inner"><div class="hero-copy">'
                    f'<h1 class="hero-title">{e(site["name"])}</h1><p class="hero-summary">The first story is on its way.</p>'
                    f'</div></div></section>')
    body.append(HOW_TO)
    if parashot:
        body.append(f"""<section class="library" id="library">
  <div class="section-head">
    <p class="kicker">The library</p>
    <h2>Every story so far</h2>
    <p class="section-sub">In Torah order. Each one starts with "the story so far," so you can jump in anywhere.</p>
  </div>
  {library(parashot, r, featured["slug"] if featured else "")}
</section>""")
    body.append(footer(site, r))
    image = f"parashot/{featured['slug']}/cover.jpg" if featured else None
    return (head(site, title, desc, r, image=image) + "<body>\n" + "\n".join(body)
            + deck_json([featured] if featured else [], r, site) + scripts(site, r) + "</body>\n</html>\n")


def page_parasha(site, p, prev_p, next_p, by_order):
    r = "../"
    slug = p["slug"]
    title = f"Parashat {p['name']}: {p['title']} | {site['name']}"
    desc = p.get("summary") or f"Parashat {p['name']}, told as an illustrated story for kids. {site['description']}"
    w, h = (p.get("slideSize") or [1600, 900])
    th = round(400 * h / w)
    alts = p.get("slideText", [])
    thumbs = "".join(
        f'<li><button class="thumb" type="button" data-present="{slug}" data-slide="{i}" data-fullscreen '
        f'aria-label="Present from slide {i}">'
        f'<img src="{r}parashot/{slug}/thumbs/{i:03d}.webp" width="400" height="{th}" loading="lazy" '
        f'alt="{e(alts[i - 1][:160] if i - 1 < len(alts) else f"Slide {i}")}">'
        f'<span class="thumb-n">{i}</span><span class="thumb-play">{ICON_PLAY}</span></button></li>'
        for i in range(1, p["slides"] + 1))

    sb = p.get("storybook")
    storybook = ""
    if sb:
        mb = sb.get("bytes", 0) / 1e6
        storybook = f"""<div class="side-card side-card--book">
      <a class="book-cover" href="{storybook_href(p, r)}" target="_blank" rel="noopener"><img src="{r}parashot/{slug}/{sb['cover']}" alt="Storybook cover" loading="lazy"></a>
      <div>
        <h3>The storybook</h3>
        <p>The same story as a picture book, {sb.get("pages", "")} pages, with questions at the end. Print it before Shabbat for the table.</p>
        <a class="btn btn-navy" href="{storybook_href(p, r)}" target="_blank" rel="noopener">{ICON_BOOK}<span>Open PDF</span></a>
        <p class="fine">{mb:.1f} MB &middot; prints on Letter or A4</p>
      </div>
    </div>"""

    def nav_link(q, cls, label):
        if not q:
            return '<span></span>'
        return (f'<a class="pnav pnav--{cls}" href="{r}{q["slug"]}/"><span class="pnav-label">{label}</span>'
                f'<span class="pnav-name">{e(q["name"])}</span><span class="pnav-title">{e(q["title"])}</span></a>')

    body = [topbar(site, r, back=True), hero(p, r), up_next(p, by_order, r)]
    body.append(f"""<section class="slides-section">
  <div class="slides-layout">
    <div class="slides-main">
      <div class="section-head section-head--left">
        <p class="kicker">Tap any slide to start there</p>
        <h2>All {p["slides"]} slides</h2>
      </div>
      <ol class="thumbs">{thumbs}</ol>
    </div>
    <aside class="slides-side">
      {storybook}
      <div class="side-card side-card--keys">
        <h3>Presenting tips</h3>
        <ul class="keys">
          <li><span><kbd>&rarr;</kbd><kbd>Space</kbd></span>Next slide</li>
          <li><span><kbd>&larr;</kbd></span>Back</li>
          <li><span><kbd>F</kbd></span>Full screen on / off</li>
          <li><span><kbd>G</kbd></span>See all slides</li>
          <li><span><kbd>B</kbd></span>Black screen (pause for questions)</li>
          <li><span><kbd>4</kbd><kbd>5</kbd><kbd>Enter</kbd></span>Jump to slide 45</li>
        </ul>
        <p class="fine">Presentation clickers work too. On a tablet, swipe or tap the edges.</p>
      </div>
    </aside>
  </div>
</section>
<nav class="parasha-nav" aria-label="More stories">
  {nav_link(prev_p, "prev", "&larr; Earlier")}
  {nav_link(next_p, "next", "Later &rarr;")}
</nav>""")
    body.append(footer(site, r))
    return (head(site, title, desc, r, image=f"parashot/{slug}/cover.jpg", url_path=f"{slug}/")
            + "<body>\n" + "\n".join(body) + deck_json([p], r, site) + scripts(site, r) + "</body>\n</html>\n")


def page_404(site):
    base = site["basePath"]
    return (head(site, f"Page not found | {site['name']}", site["description"], base)
            + "<body>\n" + topbar(site, base)
            + f"""<section class="hero hero--empty">
  <div class="sky" aria-hidden="true"><i class="glow"></i></div>
  <div class="hero-inner"><div class="hero-copy">
    <p class="hero-name">404</p>
    <h1 class="hero-title">This page wandered off into the desert</h1>
    <p class="hero-summary">Let's head back to this week's story.</p>
    <div class="hero-actions"><a class="btn btn-gold btn-lg" href="{base}">Take me home</a></div>
  </div></div>
</section>
""" + footer(site, base) + "</body>\n</html>\n")


# ------------------------------------------------------------------ build

def pick_featured(parashot, today):
    """This week's story: the first one whose Shabbat hasn't passed yet.

    Uploading next week's story early leaves tonight's on the home page. The new one
    takes over the day after Shabbat, when the scheduled rebuild runs (deploy.yml).
    """
    key = lambda p: (p.get("date", ""), p.get("order", 0))  # noqa: E731
    upcoming = sorted((p for p in parashot if p.get("date", "") >= today.isoformat()), key=key)
    return upcoming[0] if upcoming else max(parashot, key=key, default=None)


def build(site_url=None, quiet=False, today=None):
    site = load_site(site_url)
    site["assetVersion"] = file_hash(*sorted((ROOT / "assets").glob("*.*")))
    parashot = load_parashot()
    ordered = sorted(parashot, key=torah_sort_key)
    by_order = {p.get("order"): p for p in ordered if p.get("order", 999) != 999}
    featured = pick_featured(parashot, today or dt.date.today())

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copytree(ROOT / "assets", DIST / "assets")
    if (ROOT / "parashot").exists():
        shutil.copytree(ROOT / "parashot", DIST / "parashot",
                        ignore=shutil.ignore_patterns("parasha.json"))

    def write(rel, text):
        out = DIST / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")

    write("index.html", page_home(site, parashot, featured, by_order))
    for i, p in enumerate(ordered):
        prev_p = ordered[i - 1] if i > 0 else None
        next_p = ordered[i + 1] if i + 1 < len(ordered) else None
        write(f"{p['slug']}/index.html", page_parasha(site, p, prev_p, next_p, by_order))
    write("404.html", page_404(site))
    write(".nojekyll", "")
    if not quiet:
        size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file())
        print(f"\nBuilt {len(parashot)} parashot into dist/ ({size / 1e6:.0f} MB)"
              + (f". This week: {featured['name']}" if featured else ""))
        later = sorted((p for p in parashot if featured and p.get("date", "") > featured.get("date", "")),
                       key=lambda p: p["date"])
        if later:
            print(f"{later[0]['name']} moves to the front of the home page after Shabbat "
                  f"({nice_date(featured['date'])}).")
    return site


def serve(port=8000):
    import functools
    import http.server

    class Handler(http.server.SimpleHTTPRequestHandler):
        extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".webp": "image/webp"}

        def log_message(self, *args):  # keep the console quiet
            pass

    class Server(http.server.ThreadingHTTPServer):
        # On Windows, address reuse lets two servers share a port silently. Refuse instead.
        allow_reuse_address = False

    mimetypes.add_type("image/webp", ".webp")
    handler = functools.partial(Handler, directory=str(DIST))
    for candidate in range(port, port + 20):
        try:
            httpd = Server(("127.0.0.1", candidate), handler)
            break
        except OSError:
            continue
    else:
        sys.exit(f"No free port between {port} and {port + 19}.")
    with httpd:
        print(f"Preview: http://localhost:{candidate}/   (Ctrl+C to stop)", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Build the site into dist/")
    ap.add_argument("--site-url", help="Public URL of the site, e.g. https://example.github.io/repo/")
    ap.add_argument("--serve", action="store_true", help="Preview locally after building")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--today", type=dt.date.fromisoformat, metavar="YYYY-MM-DD",
                    help="Build as if it were this date (to preview which story the home page shows)")
    args = ap.parse_args()
    build(args.site_url, today=args.today)
    if args.serve:
        serve(args.port)


if __name__ == "__main__":
    main()
