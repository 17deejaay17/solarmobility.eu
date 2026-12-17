#!/usr/bin/env python3
"""Build the home news slider from the static tile data tools/news_static.json (CTO-193, CCO-R210, LEGAL-R71, LEGAL-N66).

Usage: python3 tools/build_news.py BUILD_DATE(dd.mm.yyyy)
       python3 tools/build_news.py --csv URL_OR_PATH [--date dd.mm.yyyy] [--dry-run]

CSV mode (CTO-199, CTO-N149, CCO-R271): reads the published CSV of tab 'News export' of the ViPV News Ledger
(columns ID, Published, First checked, Source, Link, Tile headline, Tile fact, Tile icon; only rows with
R = yes and a tile headline). Expiry = Published + 90 days, or First checked + 90 days where Published is not
confirmed (LEGAL-R71 (7), (8)); the source line shows the date only where Published is filled. Order: newest
first by that date, ID as tie break (CCO-R188), at most 5. Any other column or a malformed row aborts.

Launch variant: the five strings of each tile are baked from tools/news_static.json (id, icon, headline, fact,
publisher, published or empty, link, expires). A tile is dropped when BUILD_DATE is after its expiry date (LEGAL-R71 (8)).
Fewer than 3 tiles left: the cleared thin week box (title 'Latest from solar mobility', LEGAL-R66 (1a)) with the tiles left;
no tile left: the box is left out. 'Source: {publisher}, {dd.mm.yyyy}' only where published is filled, else 'Source: {publisher}'.
Output goes between <!--home-news--> and <!--/home-news--> in index.html. Python 3 standard library only.
"""
import csv, html, io, json, re, sys, datetime, pathlib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
IDX = ROOT / "index.html"

MAX_TILES = 5          # CCO-R205 (1)
MIN_TILES = 3          # fewer: box instead of the slider, CCO-R188
MAX_AGE_DAYS = 90      # CCO-R188, CCO-R205
H_SLIDER = "Latest news from solar on vehicles"   # CCO-R205 (2), Legal check pending (CCO-R205 3a)
H_THIN = "Latest from solar mobility"            # CCO-R205 (3a), Legal check pending
COL_S, COL_T = "Tile headline (CCO)", "Tile fact (CCO)"
# Tile icon (CTO-193, CCO-117 icon set v0.1, CCO-F196): the news data picks the icon, never the headline text.
# Column 'Tile icon (CCO)' holds a vehicle class slug or a type slug; empty = default. Unknown value stops the build.
COL_ICON = "Tile icon (CCO)"
ICON_DEFAULT = "insights"
ICON_VARIANT = "light"      # dark strokes on the soft card (dusk-100); inlined, no file request
ICONS = ("passenger-car", "light-vehicle-l6-l7", "van", "bus", "truck", "trailer", "refrigerated", "rail",   # vehicle classes
         "event", "insights")                                                                                 # types
ICON_DIR = ROOT / "tools" / "icons" / ICON_VARIANT

e = lambda s: html.escape(s, quote=True)


def pdate(s):
    m = re.fullmatch(r"\s*(\d{1,2})\.(\d{1,2})\.(\d{4})\s*", s or "")
    if not m:
        return None
    try:
        return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def load_static(build):
    data = json.load(open(ROOT / "tools" / "news_static.json", encoding="utf-8"))
    out, dropped = [], []
    for t in data:
        exp = pdate(t.get("expires"))
        if exp is None:
            sys.exit("tile %s has no valid expiry date" % t.get("id"))
        if build > exp:
            dropped.append(t["id"])
            continue
        if not re.fullmatch(r"https://[^\s\"'<>]+", t["link"].strip()) or not t["publisher"].strip() or not t["headline"].strip():
            sys.exit("tile %s incomplete" % t["id"])
        pub = pdate(t.get("published")) if t.get("published") else None
        if t.get("published") and pub is None:
            sys.exit("tile %s has an invalid published date" % t["id"])
        out.append((pub, t))
    return out, dropped


NEWS_COLS = ["ID", "Published", "First checked", "Source", "Link", "Tile headline", "Tile fact", "Tile icon"]


def load_csv(src, build):
    if re.match(r"https?://", src):
        if not src.startswith("https://docs.google.com/spreadsheets/"):
            sys.exit("CSV URL is not a Google Sheets publish URL")
        with urllib.request.urlopen(src, timeout=60) as f:
            raw = f.read().decode("utf-8")
    else:
        raw = pathlib.Path(src).read_text(encoding="utf-8")
    if raw.lstrip().lower().startswith("<"):
        sys.exit("CSV source returned HTML, not CSV (tab not published?)")
    rows = [r for r in csv.reader(io.StringIO(raw)) if any(c.strip() for c in r)]
    if not rows or [h.strip() for h in rows[0]] != NEWS_COLS:
        sys.exit("News export header differs from %s" % NEWS_COLS)
    out, dropped = [], []
    for r in rows[1:]:
        r = (r + [""] * 8)[:8]
        rid, pub_s, fc_s, publisher, link, head, fact, icon = [c.strip() for c in r]
        pub, fc = pdate(pub_s), pdate(fc_s)
        if (pub_s and pub is None) or fc is None:
            sys.exit("row %s: Published must be empty or dd.mm.yyyy, First checked dd.mm.yyyy" % rid)
        base = pub or fc
        exp = base + datetime.timedelta(days=MAX_AGE_DAYS)
        if build > exp:
            dropped.append(rid)
            continue
        if base > build:
            sys.exit("row %s: date after the build date" % rid)
        t = {"id": rid, "icon": icon, "headline": head, "fact": fact, "publisher": publisher, "published": pub_s, "link": link}
        if not re.fullmatch(r"https://[^\s\"'<>]+", link) or not publisher or not head:
            sys.exit("tile %s incomplete" % rid)
        out.append((pub, base, t))
    out.sort(key=lambda x: (-x[1].toordinal(), x[2]["id"]))
    return [(pub, t) for pub, _, t in out], dropped


def icon_svg(r):
    slug = (r.get("icon") or "").strip().lower() or ICON_DEFAULT
    if slug not in ICONS:
        sys.exit("unknown tile icon %r in tile %s" % (slug, r.get("id")))
    svg = (ICON_DIR / ("sm-icon-%s-%s.svg" % (slug, ICON_VARIANT))).read_text(encoding="utf-8").strip()
    svg = re.sub(r'\s+width="48"\s+height="48"', "", svg, count=1)
    svg = svg.replace("<svg ", '<svg class="news-ico" data-icon="%s" aria-hidden="true" focusable="false" ' % slug, 1)
    return re.sub(r"\n\s*", "", svg)


def tile(i, n, d, r):
    head = r["headline"].strip()
    fact = (r.get("fact") or "").strip()
    pub = r["publisher"].strip()
    if fact and (not fact.endswith(".") or re.search(r"[.!?]\s+\S", fact)):
        sys.exit("fact is not one sentence ending with a full stop: %s" % r["id"])
    cur = ' cur' if i == 0 else ''
    src = "Source: %s%s" % (e(pub), (", " + d.strftime("%d.%m.%Y")) if d else "")
    return ('<article class="news-tile%s" role="group" aria-roledescription="slide" aria-label="%d of %d">'
            '%s<h3>%s</h3>%s<p class="src">%s</p>'
            '<a class="more" href="%s" rel="noopener noreferrer" target="_blank">Read at %s</a></article>') % (
        cur, i + 1, n, icon_svg(r), e(head), ('<p class="fact">%s</p>' % e(fact)) if fact else "",
        src, e(r["link"].strip()), e(pub))


def main():
    dry = "--dry-run" in sys.argv
    if "--csv" in sys.argv:
        src = sys.argv[sys.argv.index("--csv") + 1]
        d = sys.argv[sys.argv.index("--date") + 1] if "--date" in sys.argv else datetime.datetime.now().strftime("%d.%m.%Y")
        build = datetime.datetime.strptime(d, "%d.%m.%Y").date()
        shown, dropped = load_csv(src, build)
    else:
        d = sys.argv[1]
        build = datetime.datetime.strptime(d, "%d.%m.%Y").date()
        shown, dropped = load_static(build)
    ids = [r["id"] for _, r in shown]
    if len(ids) != len(set(ids)):
        sys.exit("duplicate tile id, abort")
    shown = shown[:MAX_TILES]
    slider = len(shown) >= MIN_TILES      # fewer than 3 left: thin week box (LEGAL-R66 (1a))
    n = len(shown)
    tiles = "".join(tile(i, n, d, r) for i, (d, r) in enumerate(shown))
    if slider:
        box = ('<!--home-news--><section class="hcard soft news" id="news" data-mode="slider" role="region" '
               'aria-roledescription="carousel" aria-labelledby="news-h">\n'
               '      <h2 class="eyebrow" id="news-h">%s</h2>\n'
               '      <div class="news-track">%s</div>\n'
               '      <div class="news-ctl"><button type="button" class="news-prev" aria-label="Previous news">&#8249;</button>'
               '<span class="news-pos" aria-live="polite">1 / %d</span>'
               '<button type="button" class="news-next" aria-label="Next news">&#8250;</button></div>\n'
               '    </section><!--/home-news-->') % (e(H_SLIDER), tiles, n)
    elif n == 0:
        box = '<!--home-news--><!--/home-news-->'
    else:
        box = ('<!--home-news--><section class="hcard soft news" id="news" data-mode="box" aria-labelledby="news-h">\n'
               '      <h2 class="eyebrow" id="news-h">%s</h2>\n'
               '      <div class="news-track">%s</div>\n'
               '    </section><!--/home-news-->') % (e(H_THIN), tiles)
    # asserts: no image, no external resource, only https links of the qualifying rows
    if re.search(r"<img|url\(|src=|<iframe|<script|og:image|srcset|<link|<image|<use|xlink|<style", box, re.I):
        sys.exit("news box carries an image or resource reference")
    if box.count("<svg") != n or box.count('aria-hidden="true"') != n or re.search(r"<svg[^>]*\s(href|role|aria-label)=|<title|<desc", box):
        sys.exit("news icons: one decorative inline svg per tile expected")
    hrefs = re.findall(r'<a [^>]*href="([^"]+)"', box)
    allowed = {e(r["link"].strip()) for _, r in shown}
    if set(hrefs) != allowed or any(not h.startswith("https://") for h in hrefs):
        sys.exit("news box links differ from the qualifying rows")
    if box.count("<article") != n or n > MAX_TILES:
        sys.exit("tile count wrong")
    h = IDX.read_text(encoding="utf-8")
    h2, k = re.subn(r"<!--home-news-->.*?<!--/home-news-->", lambda m: box, h, flags=re.S)
    if k != 1:
        sys.exit("home news markers not found")
    state = "unchanged, nothing written" if h2 == h else ("dry run, nothing written (would change)" if dry else "written")
    if h2 != h and not dry:
        IDX.write_text(h2, encoding="utf-8")
    print("news build %s: %s; shown %d %s, dropped expired %s, mode %s" % (
        d, state, n, ids, dropped, "slider" if slider else ("box" if n else "none")))


if __name__ == "__main__":
    main()
