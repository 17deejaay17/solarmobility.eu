#!/usr/bin/env python3
"""Build jobs/index.html from companies.json and jobs/openings.json (CTO-198).

Usage: python3 tools/build_jobs.py

companies.json is the Companies export of the ViPV News Ledger (CTO-109): only
publish = yes rows, each with careers_url and jobs_scope (all, filtered, none).
A company is listed on the Careers page when jobs_scope is all or filtered;
none keeps it off the page. jobs/openings.json holds the openings confirmed on
the employers' own career pages, by company_id. An opening of a company that is
not listed is dropped and reported. Python 3 standard library only.
"""
import html, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
COMPANIES = ROOT / "companies.json"
OPENINGS = ROOT / "jobs" / "openings.json"
OUT = ROOT / "jobs" / "index.html"

COUNTRIES = {"NL": "Netherlands", "DE": "Germany", "BE": "Belgium", "IT": "Italy", "IL": "Israel",
             "US": "United States", "AT": "Austria", "DK": "Denmark", "FI": "Finland", "FR": "France",
             "JP": "Japan", "SE": "Sweden", "UK": "United Kingdom", "GB": "United Kingdom", "CA": "Canada",
             "ES": "Spain", "PL": "Poland", "CH": "Switzerland", "PT": "Portugal", "CN": "China", "KR": "South Korea"}
SCOPES = {"all", "filtered", "none"}

e = lambda s: html.escape(s or "", quote=True)


def load():
    companies = json.loads(COMPANIES.read_text(encoding="utf-8"))
    companies = companies["companies"] if isinstance(companies, dict) else companies
    ops = json.loads(OPENINGS.read_text(encoding="utf-8"))
    errors = []
    listed = {}
    for p in companies:
        scope = (p.get("jobs_scope") or "").strip()
        if scope not in SCOPES:
            errors.append(f"{p['company_id']}: jobs_scope '{scope}' not one of all, filtered, none")
            continue
        if scope == "none":
            continue
        url = (p.get("careers_url") or "").strip()
        if not url.startswith("https://"):
            errors.append(f"{p['company_id']}: jobs_scope {scope} needs an https careers_url")
            continue
        listed[p["company_id"]] = p
    if errors:
        sys.exit("build_jobs: " + "; ".join(errors))
    openings, dropped = [], []
    for o in ops["openings"]:
        (openings if o["company_id"] in listed else dropped).append(o)
    default = ops["checked"]
    by_company = ops.get("checked_by_company", {})
    checked = {cid: by_company.get(cid, default) for cid in listed}
    for o in openings:
        checked[o["company_id"]] = max(checked[o["company_id"]], o["retrieved"], key=dmy)
    return listed, openings, dropped, checked


def dmy(d):
    day, month, year = d.split(".")
    return (int(year), int(month), int(day))


def build():
    listed, openings, dropped, checked = load()
    by_name = sorted(listed.values(), key=lambda p: p["name"].lower())
    with_open = {o["company_id"] for o in openings}
    options = "".join(f'<option value="{e(p["company_id"])}">{e(p["name"])}</option>' for p in by_name)
    lis = "".join(
        f'<li class="opening" data-company="{e(o["company_id"])}"><div class="o-main"><h3><a href="{e(o["url"])}" target="_blank" rel="noopener">{e(o["title"])}</a></h3>'
        f'<p class="muted">{e(listed[o["company_id"]]["name"])} · {e(o["location"])}</p></div>'
        f'<p class="o-src small muted">Source: {e(listed[o["company_id"]]["name"])} career page, retrieved {e(o["retrieved"])}</p></li>'
        for o in openings)
    cards = "".join(
        f'<li class="ecard" data-company="{e(p["company_id"])}"><h3>{e(p["name"])}</h3>'
        f'<p>{e(p["city"])}, {e(COUNTRIES.get(p["country"], p["country"]))}<br/><span class="small">Checked {e(checked[p["company_id"]])}</span></p>'
        f'<a href="{e(p["careers_url"])}" target="_blank" rel="noopener">Check their career page</a></li>'
        for p in by_name if p["company_id"] not in with_open)
    page = TEMPLATE.replace("{OPTIONS}", options).replace("{OPENINGS}", lis).replace("{CARDS}", cards).replace("{CHECKED}", e(max(checked.values(), key=dmy)))
    OUT.write_text(page, encoding="utf-8")
    print(f"build_jobs: {len(by_name)} companies listed, {len(openings)} openings, {len(by_name) - len(with_open)} without a confirmed opening")
    for o in dropped:
        print(f"build_jobs: dropped opening '{o['title']}', company {o['company_id']} not listed")


TEMPLATE = """<!DOCTYPE html>

<html lang="en">
<head>
<meta charset="utf-8"/>
<meta content="width=device-width, initial-scale=1" name="viewport"/>
<title>Careers in solar mobility: roles around vehicle solar companies</title>
<meta content="Open roles at many of the companies on the solar mobility company map, linked straight to each company's own career page." name="description"/>
<link href="https://solarmobility.eu/jobs/" rel="canonical"/>
<link href="../assets/favicon.svg" rel="icon" type="image/svg+xml"/>
<link href="../assets/site.css" rel="stylesheet"/>
<meta content="website" property="og:type"/>
<meta content="Solar Mobility" property="og:site_name"/>
<meta content="Careers in solar mobility: roles around vehicle solar companies" property="og:title"/>
<meta content="Open roles at many of the companies on the solar mobility company map, linked straight to each company's own career page." property="og:description"/>
<meta content="https://solarmobility.eu/jobs/" property="og:url"/>
<meta content="https://solarmobility.eu/assets/og.png" property="og:image"/>
<meta content="1200" property="og:image:width"/>
<meta content="630" property="og:image:height"/>
<meta content="summary_large_image" name="twitter:card"/>
<meta content="#2B1F45" name="theme-color"/>
<script type="application/ld+json">{"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"Solar Mobility","item":"https://solarmobility.eu/"},{"@type":"ListItem","position":2,"name":"Careers","item":"https://solarmobility.eu/jobs/"}]}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
<a class="brand" href="../index.html"><img src="../assets/logo-dark.svg" alt="Solar Mobility, home" width="104" height="73"/></a>
<nav aria-label="Main"><a href="../map/index.html">Company map</a><a href="../tenders/index.html">Tenders</a><a href="../funding/index.html">Funding</a><a aria-current="page" href="../jobs/index.html">Careers</a></nav>
</div></header>
<main id="main">
<div class="wrap">
<div class="page-head"><p class="eyebrow">Careers</p>
<h1>Careers in solar mobility</h1>
<p class="lead">Selected open roles at the companies on our company map, each linked to the posting on the employer's own career page.</p>
</div>
<form aria-label="Filter openings" class="filters" onsubmit="return false">
<label>Company<select id="f-company"><option value="">All companies</option>{OPTIONS}</select></label>

<p aria-live="polite" class="count" id="f-count"></p>
</form>
<h2 class="h2s">Confirmed openings</h2><p class="sub">Each role was open on the employer's own career page on the date shown.</p><p class="boxnote" hidden="" id="f-empty">No confirmed opening for this company right now.</p><ul class="openings olist" id="openings">{OPENINGS}</ul><h2 class="h2s" style="margin-top:44px">No solar mobility opening confirmed</h2><p class="sub">We checked each employer's career page on the date shown and found no solar mobility role. Roles change, so have a look yourself.</p><ul class="egrid" id="others" style="list-style:none;margin:0;padding:0">{CARDS}</ul>

<script>
(function(){
  var sel=document.getElementById('f-company'),
      items=[].slice.call(document.querySelectorAll('#openings .opening')),
      others=[].slice.call(document.querySelectorAll('#others .ecard')),
      cnt=document.getElementById('f-count'),empty=document.getElementById('f-empty');
  function apply(){
    var p=sel.value,n=0;
    items.forEach(function(li){var ok=!p||li.dataset.company===p;li.hidden=!ok;if(ok)n++;});
    others.forEach(function(li){li.hidden=!!p&&li.dataset.company!==p;});
    cnt.textContent=n+(n===1?' confirmed opening':' confirmed openings');
    empty.hidden=n>0;
    try{history.replaceState(null,'',p?'#'+p:location.pathname);}catch(e){}
  }
  var h=location.hash.slice(1); if(h&&sel.querySelector('option[value="'+h+'"]')) sel.value=h;
  sel.addEventListener('change',apply); apply();
})();
</script>
<div class="notes">
<p>Hiring in solar mobility and not listed? Write to <a class="nobr" href="mailto:info@dja-advisory.com?subject=Jobs%20listing">info@dja-advisory.com</a>.</p>
<p>Last update: {CHECKED}. We are not a recruitment agency; applications go directly to the employer.</p>
</div>
</div>
</main>
<footer><div class="wrap">
<p><a href="../impressum/index.html">Impressum</a> · <a href="../datenschutz/index.html">Datenschutz</a> · <a href="../map/index.html">Company map</a> · <a href="../tenders/index.html">Tenders</a> · <a href="../funding/index.html">Funding</a> · <a href="../jobs/index.html">Careers</a></p>
</div></footer>
</body>
</html>
"""

if __name__ == "__main__":
    build()
