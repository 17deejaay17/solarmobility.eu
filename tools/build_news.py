#!/usr/bin/env python3
"""Build the home news slider from tab News rows of the ViPV News Ledger (CTO-193, spec CCO-R205, CCO-R188).

Usage: python3 tools/build_news.py ROWS.json BUILD_DATE(dd.mm.yyyy)

ROWS.json is a list of row objects with the News header, columns A to T (S 'Tile headline (CCO)',
T 'Tile fact (CCO)'). It is read from outside the repo and never committed. Only the columns
ID, Published, Source, Link, Publish (CCO), S and T are used; no other cell reaches the output.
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

e = lambda s: html.escape(s, quote=True)


def pdate(s):
    m = re.fullmatch(r"\s*(\d{1,2})\.(\d{1,2})\.(\d{4})\s*", s or "")
    if not m:
        return None
    try:
        return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def icon_kind(text):
    t = " " + text.lower() + " "
    if "drone" in t:
        return "drone"
    if re.search(r"\bbus(es)?\b|coach", t):
        return "bus"
    if re.search(r"reefer|trailer|truck|lorry|\bvan(s)?\b|haulier|freight", t):
        return "truck"
    if re.search(r"\bcars?\b|\bevs?\b|bonnet|roof|passenger", t):
        return "car"
    return "sun"


# Own graphic, Solar Mobility palette (site.css tokens), no photo, no logo, no external reference.
ICONS = {
    "car": '<path d="M96 84h128a8 8 0 0 0 8-8V70a10 10 0 0 0-8-10l-14-3-14-15a10 10 0 0 0-7-3h-44a10 10 0 0 0-8 4l-12 14-14 4a10 10 0 0 0-8 10v5a8 8 0 0 0 8 8z"/><circle cx="124" cy="86" r="11"/><circle cx="196" cy="86" r="11"/>',
    "truck": '<path d="M70 38h112v46H70z"/><path d="M190 52h28l14 18v14h-42z"/><circle cx="96" cy="88" r="10"/><circle cx="144" cy="88" r="10"/><circle cx="212" cy="88" r="10"/>',
    "bus": '<rect x="74" y="36" width="172" height="48" rx="10"/><circle cx="110" cy="88" r="10"/><circle cx="210" cy="88" r="10"/>',
    "drone": '<rect x="140" y="52" width="40" height="18" rx="8"/><path d="M118 46h84M126 46v-8M194 46v-8M120 78h80" stroke="#46366B" stroke-width="5" stroke-linecap="round" fill="none"/><path d="M110 38h32M178 38h32" stroke="#46366B" stroke-width="5" stroke-linecap="round" fill="none"/>',
    "sun": '<rect x="108" y="58" width="104" height="26" rx="4"/>',
}
WINDOWS = {
    "car": '<path fill="#D9D1EE" d="M118 60l8-10h30v10zM164 50h20l10 10h-30z"/>',
    "truck": '',
    "bus": '<g fill="#D9D1EE"><rect x="86" y="46" width="28" height="18" rx="3"/><rect x="122" y="46" width="28" height="18" rx="3"/><rect x="158" y="46" width="28" height="18" rx="3"/><rect x="194" y="46" width="40" height="18" rx="3"/></g>',
    "drone": '',
    "sun": '',
}
SOLAR_STRIP = {  # gold solar strip on the roof or body, the topic of the site
    "car": '<rect x="118" y="57" width="82" height="4" rx="2" fill="#D9A82B"/>',
    "truck": '<rect x="74" y="42" width="104" height="6" rx="2" fill="#D9A82B"/>',
    "bus": '<rect x="82" y="38" width="156" height="5" rx="2" fill="#D9A82B"/>',
    "drone": '<rect x="148" y="54" width="24" height="5" rx="2" fill="#D9A82B"/>',
    "sun": '<rect x="112" y="62" width="96" height="6" rx="2" fill="#D9A82B"/>',
}


def art(kind):
    return ('<svg class="news-art" viewBox="0 0 320 112" aria-hidden="true" focusable="false">'
            '<rect width="320" height="112" fill="#D9D1EE"/>'
            '<circle cx="262" cy="30" r="14" fill="#D9A82B"/>'
            '<path d="M262 6v6M262 48v6M238 30h6M280 30h6M245 13l4 4M275 43l4 4M279 13l-4 4M249 43l-4 4" stroke="#D9A82B" stroke-width="3" stroke-linecap="round"/>'
            '<rect y="100" width="320" height="12" fill="#46366B"/>'
            '<g fill="#2B1F45">%s</g>%s%s</svg>' % (ICONS[kind], WINDOWS[kind], SOLAR_STRIP[kind]))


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


def tile(i, n, d, r):
    head = r[COL_S].strip()
    fact = (r.get(COL_T) or "").strip()
    pub = r["Source"].strip()
    if fact and (not fact.endswith(".") or re.search(r"[.!?]\s+\S", fact)):
        sys.exit("fact is not one sentence ending with a full stop: %s" % r["ID"])
    kind = icon_kind(head + " " + fact)
    cur = ' cur' if i == 0 else ''
    return ('<article class="news-tile%s" role="group" aria-roledescription="slide" aria-label="%d of %d">%s'
            '<h3>%s</h3>%s<p class="src">Source: %s, %s</p>'
            '<a class="more" href="%s" rel="noopener noreferrer">Read at %s</a></article>') % (
        cur, i + 1, n, art(kind), e(head), ('<p class="fact">%s</p>' % e(fact)) if fact else "",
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
    if re.search(r"<img|url\(|src=|<iframe|<script|og:image|srcset|<link", box, re.I):
        sys.exit("news box carries an image or resource reference")
    hrefs = re.findall(r'href="([^"]+)"', box)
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
