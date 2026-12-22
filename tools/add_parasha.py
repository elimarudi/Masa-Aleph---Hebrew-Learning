"""Add this week's parasha to the site.

    python tools/add_parasha.py "C:/Users/eli/Downloads/parasha/Vayechi-Projector.pdf" "C:/Users/eli/Downloads/parasha/Vayechi-Storybook.pdf"
    python tools/add_parasha.py C:/Users/eli/Downloads/parasha          # every PDF in a folder

Landscape PDFs become the slideshow; portrait PDFs become the printable storybook.
The parasha name, title and verses are read from the PDF itself. The Shabbat date is
looked up on hebcal.com (override with --date). Then the site is rebuilt into dist/.

Requires: pip install -r tools/requirements.txt
"""

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import torah  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PARASHOT_DIR = ROOT / "parashot"

SLIDE_WIDTH = 1600      # px; looks sharp full-screen on a 1080p TV, ~120 KB per slide
SLIDE_QUALITY = 75
THUMB_WIDTH = 400
THUMB_QUALITY = 62
COVER_WIDTH = 1200      # JPEG used for WhatsApp / social link previews

BOOK_RE = r"(Bereshit|Bereishit|Shemot|Vayikra|Bamidbar|Devarim)"
VERSES_RE = re.compile(BOOK_RE + r"\s+(\d+:\d+\s*[–—-]\s*\d+(?::\d+)?)")


def log(msg=""):
    print(msg, flush=True)


# ---------------------------------------------------------------- PDF reading

def read_pdf(path: Path):
    import pymupdf

    doc = pymupdf.open(path)
    first = doc[0].rect
    meta = doc.metadata or {}
    info = {
        "path": path,
        "pages": doc.page_count,
        "kind": "slides" if first.width >= first.height else "storybook",
        "title": (meta.get("title") or "").strip(),
        "subject": (meta.get("subject") or "").strip(),
        "texts": [" ".join(p.get_text().split()) for p in doc],
        "lines": [[ln.strip() for ln in p.get_text().splitlines() if ln.strip()] for p in doc],
    }
    info["name"] = detect_name(info, path)
    return info


def detect_name(info, path: Path):
    m = re.search(r"Parashat\s+([^|/·•,]+)", info["title"]) or re.search(r"Parashat\s+([^|/·•,]+)", info["subject"])
    if m:
        return m.group(1).strip()
    for lines in info["lines"][:1]:
        for ln in lines:
            m = re.match(r"Parashat\s+(.+)", ln)
            if m:
                return m.group(1).strip()
    stem = re.split(r"[-_ ](projector|storybook|slides|book|slideshow)", path.stem, flags=re.I)[0]
    return stem.replace("_", " ").strip()


def story_title(info):
    parts = [p.strip() for p in info["title"].split("|") if p.strip()]
    parts = [p for p in parts if not re.match(r"Parashat\b", p, re.I)
             and not re.search(r"picture book|storybook|slideshow", p, re.I)]
    return parts[0] if parts else ""


def find_verses(*infos):
    for info in infos:
        if not info:
            continue
        m = VERSES_RE.search(info["subject"]) or VERSES_RE.search(" ".join(info["texts"][:2]))
        if m:
            book = "Bereshit" if m.group(1) == "Bereishit" else m.group(1)
            span = re.sub(r"\s*[-—–]\s*", "–", m.group(2))
            return f"{book} {span}"
    return ""


def next_week_teaser(info):
    """The last slide is usually 'Next Friday, Vayechi | Yosef brings his two sons ...'."""
    lines = info["lines"][-1] if info["lines"] else []
    if not lines or not re.match(r"next (friday|week|shabbat)", lines[0], re.I):
        return None
    head = re.sub(r"^next (friday|week|shabbat)\s*[,/:–—-]*\s*", "", lines[0], flags=re.I).strip()
    rest = lines[1:]
    if not head and rest:
        head, rest = rest[0], rest[1:]
    teaser = " ".join(" ".join(rest).split())
    found = torah.lookup(head)
    return {"name": found["name"] if found else head, "teaser": teaser}


# ---------------------------------------------------------------- rendering

_worker_doc = None


def _init_worker(pdf_path):
    global _worker_doc
    import pymupdf
    _worker_doc = pymupdf.open(pdf_path)


def _render_slide(args):
    index, out_dir = args
    import pymupdf
    from PIL import Image

    page = _worker_doc[index]
    zoom = SLIDE_WIDTH / page.rect.width
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    name = f"{index + 1:03d}.webp"
    img.save(Path(out_dir) / "slides" / name, "WEBP", quality=SLIDE_QUALITY, method=5)
    thumb = img.resize((THUMB_WIDTH, round(img.height * THUMB_WIDTH / img.width)), Image.LANCZOS)
    thumb.save(Path(out_dir) / "thumbs" / name, "WEBP", quality=THUMB_QUALITY, method=5)
    if index == 0:
        cover = img.resize((COVER_WIDTH, round(img.height * COVER_WIDTH / img.width)), Image.LANCZOS)
        cover.save(Path(out_dir) / "cover.jpg", "JPEG", quality=82, optimize=True, progressive=True)
    return img.width, img.height


def render_slides(pdf_path: Path, pages: int, out_dir: Path):
    (out_dir / "slides").mkdir(parents=True, exist_ok=True)
    (out_dir / "thumbs").mkdir(parents=True, exist_ok=True)
    workers = max(1, min(8, (os.cpu_count() or 2) - 1))
    size = None
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker, initargs=(str(pdf_path),)) as pool:
        for done, wh in enumerate(pool.map(_render_slide, [(i, str(out_dir)) for i in range(pages)], chunksize=4), 1):
            size = size or wh
            if done % 10 == 0 or done == pages:
                print(f"\r  slides: {done}/{pages}", end="", flush=True)
    print()
    return size


def make_storybook(pdf_path: Path, out_dir: Path):
    import pymupdf
    from PIL import Image

    doc = pymupdf.open(pdf_path)
    page = doc[0]
    zoom = 600 / page.rect.width
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    Image.frombytes("RGB", (pix.width, pix.height), pix.samples).save(
        out_dir / "storybook-cover.webp", "WEBP", quality=74, method=5)
    pages = doc.page_count
    # Shrink the pictures to ~150 dpi (still crisp in print); text stays vector.
    try:
        doc.rewrite_images(dpi_threshold=170, dpi_target=150, quality=78, lossy=True, lossless=True)
    except Exception as e:  # older PyMuPDF: keep the original images
        log(f"  (could not compress storybook images: {e})")
    out = out_dir / "storybook.pdf"
    doc.save(out, garbage=4, deflate=True, use_objstms=1)
    doc.close()
    return {"file": "storybook.pdf", "pages": pages, "bytes": out.stat().st_size,
            "cover": "storybook-cover.webp"}


# ---------------------------------------------------------------- dates

def shabbat_date(found, israel=False):
    """Find the Shabbat this parasha is read nearest to today, via hebcal.com."""
    if not found:
        return None
    today = dt.date.today()
    start, end = today - dt.timedelta(days=150), today + dt.timedelta(days=250)
    url = ("https://www.hebcal.com/hebcal?v=1&cfg=json&s=on&maj=off&min=off&nx=off&mf=off&ss=off"
           f"&mod=off&c=off&i={'on' if israel else 'off'}&start={start}&end={end}")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "parasha-site"}),
                                    timeout=10) as r:
            items = json.load(r).get("items", [])
    except Exception as e:
        log(f"  (hebcal.com lookup failed: {e})")
        return None
    best = None
    for it in items:
        if it.get("category") != "parashat":
            continue
        hit = torah.lookup(re.sub(r"^Parashat\s+", "", it.get("title", "")))
        if not hit or found["order"] not in hit["numbers"]:
            continue
        d = dt.date.fromisoformat(it["date"][:10])
        # Prefer this coming Shabbat or the one just past over far-away ones.
        score = abs((d - today).days) + (0 if d >= today - dt.timedelta(days=6) else 30)
        if best is None or score < best[0]:
            best = (score, d)
    return best[1] if best else None


def upcoming_saturday():
    today = dt.date.today()
    return today + dt.timedelta(days=(5 - today.weekday()) % 7)


# ---------------------------------------------------------------- main

def load_existing():
    out = {}
    for f in PARASHOT_DIR.glob("*/parasha.json"):
        try:
            out[f.parent.name] = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            pass
    return out


def collect_pdfs(paths):
    pdfs = []
    for p in paths:
        p = Path(p).expanduser()
        if p.is_dir():
            pdfs += sorted(x for x in p.iterdir() if x.suffix.lower() == ".pdf")
        elif p.suffix.lower() == ".pdf" and p.exists():
            pdfs.append(p)
        else:
            sys.exit(f"Not a PDF or folder: {p}")
    if not pdfs:
        sys.exit("No PDF files found.")
    return pdfs


def add_one(name, group, args, config, existing):
    slides = next((g for g in group if g["kind"] == "slides"), None)
    book = next((g for g in group if g["kind"] == "storybook"), None)
    if not slides:
        log(f"! Skipping {name}: no landscape slideshow PDF found (only a storybook).")
        return None

    found = torah.lookup(args.name or name)
    display = found["name"] if found else (args.name or name)
    slug = args.slug or torah.slugify(display)
    out_dir = PARASHOT_DIR / slug
    log(f"\n== Parashat {display}  ->  parashot/{slug}/")
    if not found:
        log("  (not one of the 54 weekly parashot; adding it anyway without a Hebrew name)")

    if out_dir.exists():
        if not args.replace:
            log(f"! parashot/{slug}/ already exists. Re-run with --replace to overwrite it,")
            log("  or --slug <new-name> to keep both.")
            return None
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    log(f"  slideshow: {slides['path'].name} ({slides['pages']} slides)")
    w, h = render_slides(slides["path"], slides["pages"], out_dir)

    storybook = None
    if book:
        log(f"  storybook: {book['path'].name} ({book['pages']} pages)")
        storybook = make_storybook(book["path"], out_dir)
        log(f"  storybook.pdf: {storybook['bytes'] / 1e6:.1f} MB "
            f"(was {book['path'].stat().st_size / 1e6:.1f} MB)")

    if args.date:
        date = dt.date.fromisoformat(args.date)
    else:
        date = shabbat_date(found, israel=config.get("israel", False))
        if date:
            log(f"  Shabbat date from hebcal.com: {date:%A, %B %d, %Y}")
        else:
            date = upcoming_saturday()
            log(f"  Shabbat date: {date} (this coming Saturday; use --date to change)")

    summary = args.summary or ""
    if not summary:
        # Last week's deck often ends with a teaser for this week. Use it.
        for other in existing.values():
            nxt = other.get("next") or {}
            if nxt.get("teaser") and torah.lookup(nxt.get("name", "")) and found \
                    and torah.lookup(nxt["name"])["order"] == found["order"]:
                summary = nxt["teaser"]
                log("  summary: taken from last week's 'Next Friday' slide")
                break

    data = {
        "slug": slug,
        "name": display,
        "hebrew": (found or {}).get("hebrew", ""),
        "book": (found or {}).get("book", ""),
        "order": (found or {}).get("order", 999),
        "title": args.title or story_title(slides) or (story_title(book) if book else "") or f"Parashat {display}",
        "verses": find_verses(slides, book),
        "date": date.isoformat(),
        "summary": summary,
        "slides": slides["pages"],
        "slideSize": [w, h],
        "slideText": slides["texts"],
        "storybook": storybook,
        "next": next_week_teaser(slides),
        "added": dt.date.today().isoformat(),
    }
    (out_dir / "parasha.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    total = sum(f.stat().st_size for f in out_dir.rglob("*") if f.is_file())
    log(f"  done: {data['title']} · {data['verses'] or 'no verses found'} · {total / 1e6:.1f} MB")
    if not summary:
        log('  tip: add a one-line summary with --summary "..." (shown on the website)')
    existing[slug] = data
    return data


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="PDF files and/or folders of PDFs")
    ap.add_argument("--date", help="Shabbat date, YYYY-MM-DD (default: looked up on hebcal.com)")
    ap.add_argument("--summary", help="One or two sentences shown on the website")
    ap.add_argument("--title", help="Override the story title read from the PDF")
    ap.add_argument("--name", help="Override the parasha name read from the PDF")
    ap.add_argument("--slug", help="Folder / URL name (default: the parasha name, e.g. vayechi)")
    ap.add_argument("--replace", action="store_true", help="Overwrite a parasha that is already on the site")
    ap.add_argument("--no-build", action="store_true", help="Skip rebuilding the site afterwards")
    args = ap.parse_args()

    config = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
    groups = {}
    for pdf in collect_pdfs(args.paths):
        info = read_pdf(pdf)
        key = (torah.lookup(args.name or info["name"]) or {}).get("name") or info["name"]
        groups.setdefault(key, []).append(info)

    if len(groups) > 1 and (args.slug or args.summary or args.date or args.title or args.name):
        sys.exit("--slug/--summary/--date/--title/--name only work when adding one parasha at a time.")

    existing = load_existing()
    added = []
    # Torah order, so last week's teaser is available when the following week is added.
    for name, group in sorted(groups.items(), key=lambda kv: (torah.lookup(kv[0]) or {}).get("order", 999)):
        result = add_one(name, group, args, config, existing)
        if result:
            added.append(result)

    if added and not args.no_build:
        import build
        build.build()
    if added:
        log("\nNext: preview with  python tools/build.py --serve")
        log("      then commit and push to publish.")


if __name__ == "__main__":
    main()
