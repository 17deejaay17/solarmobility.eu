#!/usr/bin/env python3
"""Build the home news slider from tab News rows of the ViPV News Ledger (CTO-193, spec CCO-R205, CCO-R188).

Usage: python3 tools/build_news.py ROWS.json BUILD_DATE(dd.mm.yyyy)

ROWS.json is a list of row objects with the News header, columns A to T (S 'Tile headline (CCO)',
T 'Tile fact (CCO)'). It is read from outside the repo and never committed. Only the columns
ID, Published, Source, Link, Publish (CCO), S, T and the optional 'Tile icon (CCO)' are used; no other cell reaches the output.
Output goes between <!--home-news--> and <!--/home-news--> in index.html. Python 3 standard library only.
"""
import html, json, re, sys, datetime, pathlib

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


def qualify(rows, build):
    limit = build - datetime.timedelta(days=MAX_AGE_DAYS)
    out, skipped = [], {"not_yes": 0, "no_headline": 0, "no_date": 0, "too_old": 0, "bad_link": 0, "no_source": 0}
    for r in rows:
        if (r.get("Publish (CCO)") or "").strip().lower() != "yes":
            skipped["not_yes"] += 1
            continue
        if not (r.get(COL_S) or "").strip():
            skipped["no_headline"] += 1
            continue
        d = pdate(r.get("Published"))
        if d is None or d > build:
            skipped["no_date"] += 1
            continue
        if d < limit:
            skipped["too_old"] += 1
            continue
        if not re.fullmatch(r"https://[^\s\"'<>]+", (r.get("Link") or "").strip()):
            skipped["bad_link"] += 1
            continue
        if not (r.get("Source") or "").strip():
            skipped["no_source"] += 1
            continue
        out.append((d, r))
    out.sort(key=lambda x: (-x[0].toordinal(), x[1]["ID"]))   # newest first, ID as tie break
    return out, skipped, limit


def icon_svg(r):
    slug = (r.get(COL_ICON) or "").strip().lower() or ICON_DEFAULT
    if slug not in ICONS:
        sys.exit("unknown tile icon %r in row %s" % (slug, r.get("ID")))
    svg = (ICON_DIR / ("sm-icon-%s-%s.svg" % (slug, ICON_VARIANT))).read_text(encoding="utf-8").strip()
    svg = re.sub(r'\s+width="48"\s+height="48"', "", svg, count=1)
    svg = svg.replace("<svg ", '<svg class="news-ico" data-icon="%s" aria-hidden="true" focusable="false" ' % slug, 1)
    return re.sub(r"\n\s*", "", svg)


def tile(i, n, d, r):
    head = r[COL_S].strip()
    fact = (r.get(COL_T) or "").strip()
    pub = r["Source"].strip()
    if fact and (not fact.endswith(".") or re.search(r"[.!?]\s+\S", fact)):
        sys.exit("fact is not one sentence ending with a full stop: %s" % r["ID"])
    cur = ' cur' if i == 0 else ''
    return ('<article class="news-tile%s" role="group" aria-roledescription="slide" aria-label="%d of %d">'
            '%s<h3>%s</h3>%s<p class="src">Source: %s, %s</p>'
            '<a class="more" href="%s" rel="noopener noreferrer">Read at %s</a></article>') % (
        cur, i + 1, n, icon_svg(r), e(head), ('<p class="fact">%s</p>' % e(fact)) if fact else "",
        e(pub), d.strftime("%d.%m.%Y"), e(r["Link"].strip()), e(pub))


def main():
    rows = json.load(open(sys.argv[1]))
    build = datetime.datetime.strptime(sys.argv[2], "%d.%m.%Y").date()
    q, skipped, limit = qualify(rows, build)
    ids = [r["ID"] for _, r in q]
    if len(ids) != len(set(ids)):
        sys.exit("duplicate news ID, abort")
    shown = q[:MAX_TILES]
    slider = len(q) >= MIN_TILES      # CCO-R188: fewer than 3 qualifying rows shows the box instead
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
    allowed = {e(r["Link"].strip()) for _, r in shown}
    if set(hrefs) != allowed or any(not h.startswith("https://") for h in hrefs):
        sys.exit("news box links differ from the qualifying rows")
    if box.count("<article") != n or n > MAX_TILES:
        sys.exit("tile count wrong")
    h = IDX.read_text(encoding="utf-8")
    h2, k = re.subn(r"<!--home-news-->.*?<!--/home-news-->", lambda m: box, h, flags=re.S)
    if k != 1:
        sys.exit("home news markers not found")
    IDX.write_text(h2, encoding="utf-8")
    print("news build %s: rows %d, qualify %d (limit %s), shown %d %s, mode %s, skipped %s" % (
        sys.argv[2], len(rows), len(q), limit.strftime("%d.%m.%Y"), n, ids[:MAX_TILES], "slider" if slider else "box", skipped))


if __name__ == "__main__":
    main()
