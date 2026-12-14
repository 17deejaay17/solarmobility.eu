#!/usr/bin/env python3
"""Build map/index.html pins, company list and filters from companies.json (CTO-109, CTO-201).

companies.json is the Companies export of the ViPV News Ledger (tab Export, cell A2):
only rows with map yes, status verified and publish yes (CTO-F30).

Usage:
  python3 tools/build_map.py --export export.json --date 10.12.2026
      writes companies.json ({"updated", "companies"}) from the raw Export cell, then rebuilds the map
  python3 tools/build_map.py
      rebuilds map/index.html from the current companies.json

Only the parts between the existing markers are replaced: the pin group in the SVG,
the company list, the country and vehicle class options and the "Last update" date.
Everything else in map/index.html stays byte identical.
Projection: plate carree as in the Natural Earth outlines, x = (lon + 180) * 6.69118, y = 840 - 10 * lat.
Pins: companies within 30 km share one pin.
"""
import argparse
import html
import json
import math
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
MAP = ROOT / "map" / "index.html"
COMPANIES = ROOT / "companies.json"

KX, BX, KY, BY = 6.69118, 1204.4348, -10.00117, 840.0614
CLUSTER_KM = 30.0

COUNTRIES = {
    "AT": "Austria", "BE": "Belgium", "CA": "Canada", "CH": "Switzerland", "CN": "China",
    "CZ": "Czechia", "DE": "Germany", "DK": "Denmark", "ES": "Spain", "FI": "Finland",
    "FR": "France", "GB": "United Kingdom", "IE": "Ireland", "IL": "Israel", "IT": "Italy",
    "JP": "Japan", "KR": "South Korea", "NL": "Netherlands", "NO": "Norway", "PL": "Poland",
    "PT": "Portugal", "SE": "Sweden", "US": "United States", "AU": "Australia", "IN": "India",
}
TYPES = {"supplier": "Supplier", "oem": "OEM", "startup": "Startup", "research": "Research",
         "association": "Association"}
SEGS = [("bus", "Bus"), ("truck", "Truck"), ("trailer", "Trailer"), ("van", "Van"),
        ("passenger car", "Passenger car"), ("rail", "Rail"), ("other", "Other vehicles")]
SEG_LABEL = dict(SEGS)
ALWAYS_SEGS = {"bus", "truck", "trailer", "van", "passenger car", "other"}


def e(t):
    return html.escape(str(t), quote=True)


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def check(companies):
    errors = []
    ids = set()
    for p in companies:
        pid = p.get("company_id", "")
        if not re.fullmatch(r"[a-z0-9-]+", pid) or pid in ids:
            errors.append(f"{pid}: bad or duplicate company_id")
        ids.add(pid)
        if p.get("country") not in COUNTRIES:
            errors.append(f"{pid}: country {p.get('country')} has no name in COUNTRIES")
        if p.get("org_type") not in TYPES:
            errors.append(f"{pid}: org_type {p.get('org_type')} unknown")
        for s in segs(p):
            if s not in SEG_LABEL:
                errors.append(f"{pid}: segment {s} unknown")
        for k in ("website", "source_url"):
            if not str(p.get(k, "")).startswith("https://"):
                errors.append(f"{pid}: {k} not https")
        if p.get("second_source_url") and not p["second_source_url"].startswith("https://"):
            errors.append(f"{pid}: second_source_url not https")
        if not re.fullmatch(r"\d\d\.\d\d\.\d{4}", p.get("retrieved", "")):
            errors.append(f"{pid}: retrieved not dd.mm.yyyy")
        try:
            la, lo = float(p["lat"]), float(p["lon"])
            assert -60 <= la <= 85 and -180 <= lo <= 180
        except Exception:
            errors.append(f"{pid}: lat, lon invalid")
    return errors


def segs(p):
    return [s.strip() for s in str(p.get("segments", "")).split(",") if s.strip()]


def host(url):
    h = urlparse(url).netloc
    return h[4:] if h.startswith("www.") else h


def build(companies, updated):
    s = MAP.read_text(encoding="utf-8")

    # groups: in export order, a company joins the first group with a member within CLUSTER_KM
    groups = []
    for p in companies:
        pt = (float(p["lat"]), float(p["lon"]))
        for g in groups:
            if any(km(pt, (float(q["lat"]), float(q["lon"]))) <= CLUSTER_KM for q in g):
                g.append(p)
                break
        else:
            groups.append([p])
    gid = {}
    pin_html = []
    for i, g in enumerate(groups):
        for p in g:
            gid[p["company_id"]] = f"g{i}"
        x = sum(KX * float(p["lon"]) + BX for p in g) / len(g)
        y = sum(KY * float(p["lat"]) + BY for p in g) / len(g)
        cities = []
        for p in g:
            if p["city"] not in cities:
                cities.append(p["city"])
        label = e(" and ".join(cities) + ": " + ", ".join(p["name"] for p in g))
        n = len(g)
        circle = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{3.92 if n > 1 else 2.90:.2f}" data-n="{n}"/>'
        text = f'<text x="{x:.1f}" y="{y:.1f}" font-size="3.33">{n}</text>' if n > 1 else ""
        pin_html.append(f'<g class="pin" data-g="g{i}" data-x="{x:.1f}" data-y="{y:.1f}" tabindex="0" '
                        f'role="button" aria-label="{label}"><title>{label}</title>{circle}{text}</g>')

    cards = []
    for p in sorted(companies, key=lambda p: p["name"].casefold()):
        sg = segs(p)
        dl = (f'<dt>Website</dt><dd><a href="{e(p["website"])}" rel="noopener" target="_blank">{e(host(p["website"]))}</a></dd>'
              f'<dt>Source</dt><dd><a href="{e(p["source_url"])}" rel="noopener" target="_blank">public source</a>, checked {e(p["retrieved"])}</dd>')
        if p.get("second_source_url"):
            dl += f'<dt>Also</dt><dd><a href="{e(p["second_source_url"])}" rel="noopener" target="_blank">second source</a></dd>'
        if p.get("asom_member") == "yes":
            dl += f'<dt>ASOM</dt><dd>Listed as member on the ASOM website ({e(p["retrieved"])})</dd>'
        tags = "".join(f'<span class="tag">{SEG_LABEL[x]}</span>' for x in sg)
        cards.append(
            f'<article class="company" id="p-{e(p["company_id"])}" data-g="{gid[p["company_id"]]}" data-seg="{e("|".join(sg))}" '
            f'data-country="{e(p["country"])}" data-type="{e(p["org_type"])}">\n'
            f'<div class="pc1"><h3>{e(p["name"])}</h3>\n'
            f'<p class="meta">{TYPES[p["org_type"]]} · {e(p["city"])}, {COUNTRIES[p["country"]]}</p></div>\n'
            f'<div class="pc2"><p>{e(p["one_line"])}</p>\n<p>{tags}</p></div>\n'
            f'<div class="pc3"><dl>{dl}</dl></div>\n</article>')

    # pins: replace from the first pin to the end of the last pin
    a = s.index('<g class="pin"')
    b = s.index("</g></g>\n</svg>") + len("</g>")
    s = s[:a] + "\n".join(pin_html) + s[b:]

    # list
    a = s.index('<article class="company"')
    b = s.rindex("</article>") + len("</article>")
    s = s[:a] + "".join(cards) + s[b:]

    # country options
    present = sorted({p["country"] for p in companies}, key=lambda c: COUNTRIES[c])
    opts = '<option value="">All countries</option>' + "".join(
        f'<option value="{c}">{COUNTRIES[c]}</option>' for c in present)
    s = re.sub(r'(<select id="f-country">).*?(</select>)', lambda m: m.group(1) + opts + m.group(2), s, count=1)

    # vehicle class options: the six standard ones always, rail only when a company has it
    used = {x for p in companies for x in segs(p)}
    opts = '<option value="">All vehicle classes</option>' + "".join(
        f'<option value="{k}">{v}</option>' for k, v in SEGS if k in ALWAYS_SEGS or k in used)
    s = re.sub(r'(<select id="f-seg">).*?(</select>)', lambda m: m.group(1) + opts + m.group(2), s, count=1)

    s, n = re.subn(r"Last update: \d\d\.\d\d\.\d{4}\.", f"Last update: {updated}.", s)
    if n != 1:
        sys.exit("Last update line not found exactly once")

    # asserts
    assert len(re.findall(r'<article class="company"', s)) == len(companies)
    assert len(re.findall(r'<g class="pin"', s)) == len(groups)
    assert sum(int(x) for x in re.findall(r'data-n="(\d+)"', s)) == len(companies)
    MAP.write_text(s, encoding="utf-8")
    return len(groups)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", help="raw JSON array from Export!A2")
    ap.add_argument("--date", help="update date dd.mm.yyyy, required with --export")
    a = ap.parse_args()
    if a.export:
        if not a.date or not re.fullmatch(r"\d\d\.\d\d\.\d{4}", a.date):
            sys.exit("--date dd.mm.yyyy needed with --export")
        companies = json.loads(Path(a.export).read_text(encoding="utf-8"))
        for p in companies:
            for k in ("lat", "lon"):
                p[k] = f"{float(p[k]):.4f}"
        errs = check(companies)
        if errs:
            sys.exit("\n".join(errs))
        COMPANIES.write_text(json.dumps({"updated": a.date, "companies": companies}, ensure_ascii=False, indent=1) + "\n",
                           encoding="utf-8")
    d = json.loads(COMPANIES.read_text(encoding="utf-8"))
    errs = check(d["companies"])
    if errs:
        sys.exit("\n".join(errs))
    n = build(d["companies"], d["updated"])
    print(f"map built: {len(d['companies'])} companies, {n} pins, updated {d['updated']}")


if __name__ == "__main__":
    main()
