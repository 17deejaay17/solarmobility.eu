#!/usr/bin/env python3
"""Build tenders/index.html from website sheet rows (CTO-158, design CTO-R39).

Usage: python3 tools/build_tenders.py ROWS.json BUILD_DATE(dd.mm.yyyy)

ROWS.json is a list of row objects with the website sheet header. It is read
from outside the repo and never committed. Only rows that pass are rendered;
held back rows are only counted (N), none of their fields reach the output.
Python 3 standard library only.
"""
import html, json, re, sys, datetime, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "tenders" / "index.html"

CONFIG = {
    "cutoff": "2026-11-30",          # CCO-F171
    "release": "2027-01-01",         # LEGAL-R39 (b)
}

# Strings. Cleared: LEGAL-R44, LEGAL-R46, LEGAL-R47, LEGAL-N40 (06.12.2026).
S = {
    "h1": "Public vehicle tenders: solar and energy scoring",  # LEGAL-R63 (1), cleared as written (was LEGAL-R44)
    "lead": "EU tender watch: public vehicle tenders that ask for solar or score energy use, each with its source.",  # LEGAL-R62 (2a)
    "meta": "EU tender watch for vehicle tenders that ask for solar on the vehicle or score energy use, fuel, CO2 or lifecycle cost. Each links to its source. No completeness guarantee.",  # LEGAL-R44 (2), (3)
    "tsrc": "Notices published up to 30 November 2026, from our weekly search of the sources listed in our <a href=\"#method\">method</a>. No completeness guarantee; the official notice is binding.",  # LEGAL-R39 (a), method variant
    "tsrc_a1": "Notices published up to 30 November 2026. No completeness guarantee; the official notice is binding.",  # LEGAL-R62 (2d), needs the Sources paragraph on the page
    "t1": "English titles and award criteria are our machine translations, with the original beneath; a title without an original is the notice's English title or our short description. Errors are possible; the official notice is binding.",  # LEGAL-R62 (2c)
    "t3": "Our summary: ",  # LEGAL-R46 (T3)
    "b2": "Our view: solar on the vehicle can lower energy and fuel use. Whether it earns points depends on how each tender measures the criterion, for example a standard test cycle or the bidder's own figures; check the tender documents.",  # LEGAL-R44 (B2)
    "method": "<b>Method:</b> every week we search TED, the EU's official journal for public tenders above the EU thresholds from all member states, and these national portals: BOAMP (France), Find a Tender (UK), oeffentlichevergabe.de (Germany) and Polish procurement portals; we also search the web, including trade press. "
              "We list a vehicle tender when its specification asks for solar on the vehicle, or when its published award criteria score energy use, fuel, CO2 or lifecycle cost; the criterion is shown as published, in English with the original wording beneath, with its weight where the notice gives one. "  # LEGAL-R44 (5) with LEGAL-R46 t4 ending
              "Notices below the EU thresholds therefore come mainly from those portals and from press reports. Each tender links to the source we read. Where that source is a press report, a company release or a tender aggregator rather than the official notice or the buyer's own page, the details are as reported there and may differ from the official notice, which is binding.",  # LEGAL-R41 (A)
    "sec1": "Solar on the vehicle in the tender or the delivered vehicles",  # LEGAL-R44 (6), CCO-N109 (2)
    "sec1_desc": "Tenders where PV on the bus or truck is required, scored or in the delivered spec.",
    "sec2": "Energy use in the award criteria: where solar can add benefit",  # LEGAL-R62 (2e)
    "held_n": "{n} newer notices, published since 1 December 2026, will be listed here in full from 1 January 2027.",  # LEGAL-R39 (b)
    "held_0": "Notices published since 1 December 2026 will be listed here in full from 1 January 2027.",  # LEGAL-R39 (b)
    "use_open": "OPEN. The award criteria score energy, fuel, CO2 or lifecycle cost; check the official notice for the deadline and the documents.",  # LEGAL-R44 (8)
    "use_awarded": "Awarded. The buyer scored energy, fuel, CO2 or lifecycle cost in this award; useful as a reference if it tenders again.",  # LEGAL-R44 (8), only where an award notice confirms the award
    "use_other": "Closed or status not confirmed. The award criteria score energy, fuel, CO2 or lifecycle cost; check the official notice for the status.",  # LEGAL-R44 (8)
    "sources": "Sources: TED (Tenders Electronic Daily), national procurement portals, buyers' own pages, tender aggregators, press reports and company press releases. Contacts are the buyers' procurement offices or platforms. Last updated: {build}.",  # LEGAL-R41 (B), method variant
    "sources_s1": "Sources: TED, the EU's official journal for tenders above the EU thresholds, selected national procurement portals and other public sources such as buyers' pages and press reports. Tenders below the EU thresholds therefore come mainly from a few countries and from press reports. Where a row's source is not the official notice or the buyer's page, its details are as reported there and may differ from the official notice, which is binding. Last updated: {build}.",  # LEGAL-R62 (1) cut version
}

LANGS = {"pl": "Polish", "de": "German", "ro": "Romanian", "cs": "Czech", "fr": "French", "es": "Spanish",
         "bg": "Bulgarian", "it": "Italian", "nl": "Dutch"}
# T3 'Our summary: ' follows the V/F rule in texts(), no fixed list (CCO-N112).
BANNED = ("NOT FOUND", "unknown", "[open")  # case insensitive, asserted on every built file

WAITLIST_MAILTO = ("mailto:info@dja-advisory.com?subject=Tender%20alert%20waitlist&amp;body=Please%20put%20me%20on%20the%20waitlist%20for%20the%20planned%20paid%20ad%20hoc%20tender%20alerts.%20I%20agree%20that%20Denis%20Azhar%20Unternehmensberatung%20emails%20me%20once%20at%20this%20address%20if%20and%20when%20they%20start.%20I%20can%20withdraw%20this%20at%20any%20time%20by%20email%20to%20info%40dja-advisory.com.%20Privacy%3A%20https%3A%2F%2Fsolarmobility.eu%2Fdatenschutz%2F")
ALERTBOX = ('<div class="alertbox" id="alerts"><p><b>Want email alerts for new tenders as we find them?</b> We plan paid ad hoc tender alerts from 2027. Join the free waitlist and we email you once if and when they start.</p>'  # LEGAL-R39 (d)
            '<div class="act"><a class="btn" href="' + WAITLIST_MAILTO + '">Join the alert waitlist</a>'
            '<span class="small muted">Opens your email app. We use your address only for that one email; you can withdraw at any time. <a href="../datenschutz/index.html#warteliste">Privacy policy</a></span></div></div>')  # LEGAL-R38 (4), (5)

COUNTRIES = {"PL": "Poland", "DE": "Germany", "CZ": "Czechia", "RO": "Romania", "ES": "Spain", "FR": "France",
             "IT": "Italy", "BG": "Bulgaria", "CH": "Switzerland", "NL": "Netherlands", "AT": "Austria",
             "HU": "Hungary", "SK": "Slovakia", "SI": "Slovenia", "BE": "Belgium", "DK": "Denmark", "SE": "Sweden",
             "FI": "Finland", "PT": "Portugal", "IE": "Ireland", "LU": "Luxembourg", "LT": "Lithuania",
             "LV": "Latvia", "EE": "Estonia", "GR": "Greece", "HR": "Croatia", "GB": "United Kingdom", "NO": "Norway"}

e = lambda s: html.escape(s or "", quote=True)


def first_date(s):
    m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", s or "")
    return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None


def nf(s):
    s = (s or "").strip()
    return "" if (not s or s.upper().startswith("NOT FOUND") or s.startswith("[open")) else s


def passes(r, build_iso):
    """Same rule as CTO-R39: publish yes and verified, then the date rule. Returns 'show', 'held' or None."""
    if r.get("publish", "").strip().lower() != "yes" or not r.get("verified_by", "").strip():
        return None
    if r.get("section") not in ("vehicle", "energy criteria"):
        return None
    vf = r.get("visible_from", "").strip()
    nd = r.get("notice_date", "").strip()
    eff = vf if vf else (nd if (nd and nd <= CONFIG["cutoff"]) else CONFIG["release"])
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", nd or "") and not vf:
        eff = CONFIG["release"]
    return "show" if eff <= build_iso else "held"


def state(r, build):
    st = (r.get("status") or "").lower()
    dl = first_date(r.get("deadline_or_opening"))
    if st.startswith("open"):
        if dl and dl >= build:
            return "open", "Open"
        return "other", "Deadline passed"
    if st.startswith("awarded"):
        return "awarded", "Awarded"
    if st.startswith("cancel"):
        return "other", "Cancelled"
    if st.startswith("closed"):
        return "other", "Closed"
    return "other", "Status not confirmed"


def domain(u):
    m = re.match(r"https?://(?:www\.)?([^/]+)", u or "")
    return m.group(1) if m else u


def contact_html(r):
    c = nf(r.get("contact"))
    src = nf(r.get("contact_source"))
    if not c:
        out = "Contracting office named in the notice"
    else:
        parts = []
        for p in c.split(";"):
            p = p.strip()
            m = re.match(r"^(\S+@\S+?)(\s.*)?$", p)
            u = re.match(r"^(https?://\S+)(\s.*)?$", p)
            if m:
                parts.append('<a href="mailto:%s">%s</a>%s' % (e(m.group(1)), e(m.group(1)), e(m.group(2) or "")))
            elif u:
                parts.append('<a href="%s" rel="noopener">%s</a>%s' % (e(u.group(1)), e(re.sub(r"^https?://(www\.)?", "", u.group(1)).rstrip("/")), e(u.group(2) or "")))
            else:
                parts.append(e(p))
        out = "; ".join(parts)
    if src:
        out += ' <span class="muted small">(per %s)</span>' % e(src)
    return out


def lang_name(r):
    return LANGS.get((r.get("source_language") or "").strip().lower())


def texts(r):
    """Title and criterion text shown as main text (columns U, V with fallback to E, F), original beneath.
    Returns dict: title, title_orig, detail, detail_orig, summary (T3), lang."""
    E_, F_ = (r.get("what_is_bought") or "").strip(), (r.get("solar_detail") or "").strip()
    U_, V_ = (r.get("title_en") or "").strip(), (r.get("solar_detail_en") or "").strip()
    lang = (r.get("source_language") or "").strip().lower()
    nonen = lang not in ("", "en")
    title, detail = U_ or E_, V_ or F_
    t_orig = E_ if (U_ and U_ != E_) else None
    d_orig = F_ if (V_ and V_ != F_) else None
    summary = nonen and not d_orig  # T3 by the V/F rule: non English row whose V is empty or equals F (no translation to put beside an original)
    return {"title": title, "title_orig": t_orig, "detail": detail, "detail_orig": d_orig, "summary": summary, "lang": lang, "nonen": nonen}


_NUM = r"\d+(?:[.,]\d+)?"
_TOK = r"(?:%s\s*(?:percent|points?)\b|(?:T\d+ points|weight): see the official notice)" % _NUM
# English weight parentheticals: whole parenthesis made only of English weight words ...
WEIGHT_PAREN = re.compile(r"\s*\((?:%s(?: in (?:one|the other) lots?)?(?:, )?)+\)" % _TOK, re.I)
# ... or an English weight token inside a parenthesis of the notice's own words, e.g. '(maxim 15 puncte, 15 percent)'
WEIGHT_PART = [re.compile(r"(?<=\()%s, " % _TOK, re.I), re.compile(r", %s(?=\))" % _TOK, re.I)]
WEIGHT_TOK = re.compile(_TOK, re.I)


def strip_weight(text):
    """LEGAL-R48 (1): the original line holds the notice's own words, no English weight word
    ('(n percent)', '(n points)', '(weight: see the official notice)') anywhere in it.
    Returns (text without them, list of stripped weight tokens)."""
    text = text or ""
    toks = [m.group(0) for m in WEIGHT_TOK.finditer(text)]
    out = WEIGHT_PAREN.sub("", text)
    for rx in WEIGHT_PART:
        out = rx.sub("", out)
    return re.sub(r"\s{2,}", " ", out).strip(), toks


def orig_line(text, lang, cls="orig"):
    name = LANGS.get(lang)
    if not text or not name:
        return ""
    return '<p class="%s">Original (%s): %s</p>' % (cls, name, e(text))


def award_confirmed(r):
    """LEGAL-R44 (8): the awarded line only where an award notice confirms the award."""
    return bool(re.search(r"award notice", r.get("deadline_or_opening") or "", re.I))


def article(r, build, sec):
    key, badge = state(r, build)
    t = texts(r)
    tid = "t-" + re.sub(r"[^a-z0-9-]", "-", r["tender_id"].lower())
    detail = (S["t3"] if t["summary"] else "") + t["detail"]
    if sec == 1:
        kind = {"required": "Required", "scored": "Scored", "in delivered spec": "In the delivered spec", "in spec": "In the delivered spec"}.get(r["solar_in_spec"].strip().lower(), r["solar_in_spec"])
        spec = ("Solar in the spec", "%s: %s" % (kind, detail))
        use = r.get("how_to_use", "")
        use = re.sub(r"^(Closed|Awarded|Open[^.]*)\.\s*", "", use) if use else use
    else:
        spec = ("Award criteria", "Scored: " + detail)  # LEGAL-R44 (7): the weight is part of the criterion text or reads '(weight: see the official notice)'
        use = S["use_awarded"] if (key == "awarded" and award_confirmed(r)) else (S["use_other"] if key == "awarded" else S["use_" + key])
    dl = nf(r.get("deadline_or_opening")) or "not stated"
    status_txt = (r.get("status") or "").strip()
    if not status_txt or status_txt.lower().startswith("unknown"):
        status_txt = "Status not confirmed"
    status_txt = status_txt[:1].upper() + status_txt[1:]
    sd = status_txt if dl.lower() == status_txt.lower() else "%s · %s" % (status_txt, dl)
    notice = nf(r.get("official_notice"))
    src = r.get("source_url", "")
    src_html = '<p><a href="%s" rel="noopener">%s</a>, retrieved %s</p>' % (e(src), e(domain(src)), e(r.get("retrieved", "")))
    if notice:
        src_html += '<p class="n">Notice: %s</p>' % e(notice)
    country = COUNTRIES.get(r["country"].strip(), r["country"].strip())
    return ('<article class="tender%s" id="%s" data-open="%s"><div class="top"><div><h3>%s</h3>%s<p class="buyer">%s · %s</p></div><span class="badge">%s</span></div>\n'
            '<div class="facts">\n'
            '<div><p class="k">%s</p><p>%s</p>%s</div>\n'
            '<div><p class="k">Status and deadline</p><p>%s</p></div>\n'
            '<div><p class="k">Source</p>%s</div>\n'
            '<div><p class="k">Contact</p><p>%s</p></div>\n'
            '</div>\n<p class="use">%s</p>\n</article>') % (
        " open" if key == "open" else "", tid, "1" if key == "open" else "0", e(t["title"]), orig_line(t["title_orig"], t["lang"]),
        e(r["buyer"]), e(country), e(badge),
        e(spec[0]), e(spec[1]), orig_line(strip_weight(t["detail_orig"])[0], t["lang"]), e(sd), src_html, contact_html(r), e(use))


def sort_key(r, build):
    key, _ = state(r, build)
    dl = first_date(r.get("deadline_or_opening")) or datetime.date(1900, 1, 1)
    nd = r.get("notice_date") or ""
    return (0 if key == "open" else 1, dl.toordinal() if key == "open" else -int(nd.replace("-", "") or 0))


HOME_NOTE = "English texts are our machine translations or short descriptions; originals and sources on the Tenders page. The official notice is binding."  # LEGAL-R63 (2), once, small


def home_samples(shown, held_ids, build, out_tenders):
    """Home Tenders box, LEGAL-R63 (2) / LEGAL-N58: build output only, never typed.
    Rule (fixed): published and verified rows that show on /tenders/ (passes), notice_date on or before the cutoff,
    status open with a confirmed deadline on or after the build date, nearest deadline first, tender_id as tie break.
    No held back row, no label such as best or top, no savings figure."""
    cand = [r for r in shown
            if state(r, build)[0] == "open" and first_date(r.get("deadline_or_opening"))
            and re.fullmatch(r"\d{4}-\d{2}-\d{2}", (r.get("notice_date") or "").strip())
            and r["notice_date"].strip() <= CONFIG["cutoff"]]
    cand.sort(key=lambda r: (first_date(r["deadline_or_opening"]), r["tender_id"]))
    pick = cand[:3]
    rows_html = []
    for r in pick:
        t = texts(r)
        tid = "t-" + re.sub(r"[^a-z0-9-]", "-", r["tender_id"].lower())
        detail = (S["t3"] if t["summary"] else "") + t["detail"]
        if r["section"] == "vehicle":
            kind = {"required": "Required", "scored": "Scored", "in delivered spec": "In the delivered spec", "in spec": "In the delivered spec"}.get(r["solar_in_spec"].strip().lower(), r["solar_in_spec"])
            crit = "%s: %s" % (kind, detail)
        else:
            crit = "Scored: " + detail
        country = COUNTRIES.get(r["country"].strip(), r["country"].strip())
        dl = nf(r.get("deadline_or_opening")) or "not stated"
        rows_html.append('<div class="row"><h3><a href="./tenders/index.html#%s">%s</a></h3><p>%s · %s · Deadline %s</p><p>%s</p></div>' % (
            tid, e(t["title"]), e(r["buyer"]), e(country), e(dl), e(crit)))
        # asserts: same strings as the row on /tenders/, published set only, not held back, dates
        if r["tender_id"] in held_ids:
            sys.exit("home sample is a held back row: " + r["tender_id"])
        if r["notice_date"].strip() > CONFIG["cutoff"] or first_date(r["deadline_or_opening"]) < build:
            sys.exit("home sample date rule failed: " + r["tender_id"])
        if ('<h3>%s</h3>' % e(t["title"])) not in out_tenders or e(crit) not in out_tenders:
            sys.exit("home sample strings differ from /tenders/ row: " + r["tender_id"])
    body = "".join(rows_html)
    if pick:
        body += '<div class="row"><p class="small">%s</p></div>' % e(HOME_NOTE)
    body += '<div class="row"><p><a href="./tenders/index.html">See the tenders</a></p></div>'
    box = '<!--home-tenders--><div class="hcard">\n      <p class="eyebrow">Tenders</p>\n      %s\n    </div><!--/home-tenders-->' % body
    if "Original (" in box:
        sys.exit("home box carries an Original line")
    idx = ROOT / "index.html"
    h = idx.read_text(encoding="utf-8")
    h2, n = re.subn(r"<!--home-tenders-->.*?<!--/home-tenders-->", lambda m: box, h, flags=re.S)
    if n != 1:
        sys.exit("home markers not found")
    idx.write_text(h2, encoding="utf-8")
    return [r["tender_id"] for r in pick]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    keep_method = "--method" in sys.argv
    rows = json.load(open(args[0]))
    build_s = args[1]
    build = datetime.datetime.strptime(build_s, "%d.%m.%Y").date()
    shown, n_held = [], 0
    for r in rows:
        p = passes(r, build.isoformat())
        if p == "show":
            shown.append(r)
        elif p == "held":
            n_held += 1
    ids = [r["tender_id"] for r in shown]
    if len(ids) != len(set(ids)):
        sys.exit("duplicate tender_id, abort")
    # LEGAL-R46 t3: every shown row with a source language other than English shows T2 (original line) or T3 (Our summary)
    n_t2 = n_t3 = n_nonen = n_w = 0
    for r in shown:
        t = texts(r)
        if t["nonen"]:
            n_nonen += 1
            if not (t["title_orig"] or t["detail_orig"] or t["summary"]):
                sys.exit("translation assert failed for " + r["tender_id"])
            if t["title_orig"] or t["detail_orig"]:
                n_t2 += 1
        if t["summary"]:
            n_t3 += 1
        # LEGAL-R48 assert 2: every weight stripped from the original line stands in the English Scored line of the row
        if t["detail_orig"]:
            for w in strip_weight(t["detail_orig"])[1]:
                if w.lower() not in t["detail"].lower():
                    sys.exit("stripped weight %s not in Scored line of %s" % (w, r["tender_id"]))
                n_w += 1
        if t["nonen"] and not LANGS.get(t["lang"]):
            sys.exit("unknown source language for " + r["tender_id"])
    s1 = [r for r in shown if r["section"] == "vehicle"]
    s2 = sorted([r for r in shown if r["section"] == "energy criteria"], key=lambda r: sort_key(r, build))
    opens = sorted([r for r in shown if state(r, build)[0] == "open"], key=lambda r: first_date(r["deadline_or_opening"]))
    tpl = OUT.read_text(encoding="utf-8")
    head_end = tpl.index('<div class="page-head">')
    script_start = tpl.index("<script>\n(function(){")
    head = tpl[:head_end]
    script = tpl[script_start:]
    head = re.sub(r'(<meta content=")[^"]*(" name="description"/>)', lambda m: m.group(1) + e(S["meta"]) + m.group(2), head)
    head = re.sub(r'(<meta content=")[^"]*(" property="og:description"/>)', lambda m: m.group(1) + e(S["meta"]) + m.group(2), head)
    script = re.sub(r"BUILD='[0-9.]+'", "BUILD='%s'" % build_s, script)
    total = len(shown)
    parts = [
        '<div class="page-head"><p class="eyebrow">Tenders</p>\n<h1>%s</h1>\n<p class="lead">%s</p>\n' % (e(S["h1"]), e(S["lead"])),
        '<div class="actions"><a class="btn" href="%s">Join the alert waitlist</a><a class="btn ghost" href="mailto:info@dja-advisory.com?subject=Solar%%20Mobility">Talk to us</a></div>\n</div>\n' % WAITLIST_MAILTO,
    ]
    # line (a), then T1 once (LEGAL-R46), then the Open now boxes
    parts.append('<p class="tsrc">%s</p>\n' % (S["tsrc"] if keep_method else S["tsrc_a1"]))
    parts.append('<p class="tsrc small muted" id="translation-note">%s</p>\n' % e(S["t1"]))
    for i, r in enumerate(opens[:3]):
        t = texts(r)
        orig = ""
        if t["title_orig"] and LANGS.get(t["lang"]):
            orig = '<span class="orig">Original (%s): %s</span>' % (LANGS[t["lang"]], e(t["title_orig"]))
        parts.append('<div class="opennow"%s><span class="tagg">Open now</span><p><b>%s:</b> %s. Deadline %s. %s</p><a href="#t-%s">Go to this tender</a></div>' % (
            ' style="margin-bottom:12px"' if i < min(3, len(opens)) - 1 else "", e(r["buyer"]), e(t["title"].rstrip(".")), e(nf(r["deadline_or_opening"]) or "not stated"), orig, e(r["tender_id"].lower())))
    if keep_method:
        parts.append('<div class="method" id="method"><p>%s</p></div>\n' % S["method"])
        parts.append('<div class="method" id="b2"><p>%s</p></div>\n' % e(S["b2"]))
    parts.append('<div class="heldback"><p>%s</p></div>\n' % e(S["held_n"].format(n=n_held) if n_held > 0 else S["held_0"]))
    parts.append(ALERTBOX + "\n")
    parts.append('<div class="fnote"><p id="fnote-text" aria-live="polite">Showing all %d listed tenders, open and closed.</p><button type="button" class="btn ghost" id="ftoggle" hidden></button></div>\n' % total)
    parts.append('<div id="tlist">')
    if s1:
        parts.append('<div class="tsection"><h2 class="h2s">%s <span class="muted cnt" style="font-size:18px">(%d)</span></h2><p class="muted">%s</p>' % (e(S["sec1"]), len(s1), e(S["sec1_desc"])))
        parts.append("".join(article(r, build, 1) for r in s1) + "</div>\n")
    if s2:
        parts.append('<div class="tsection"><h2 class="h2s">%s <span class="muted cnt" style="font-size:18px">(%d)</span></h2>' % (e(S["sec2"]), len(s2)))
        if not keep_method:
            parts.append('<div class="method" id="b2"><p>%s</p></div>' % e(S["b2"]))  # LEGAL-R47: B2 once under the section 2 heading
        parts.append("".join(article(r, build, 2) for r in s2) + "</div>")
    parts.append("</div>\n")
    src_p = (S["sources"] if keep_method else S["sources_s1"]).format(build=build_s)
    parts.append('<div class="notes">\n<p>Information only, no guarantee. The official notice is binding; check deadlines there.</p>\n<p%s>%s</p>\n<p>Know a tender we missed? Write to <a href="mailto:info@dja-advisory.com?subject=Tender%%20tip">info@dja-advisory.com</a>.</p>\n</div>\n</div>\n' % ("" if keep_method else ' id="sources"', e(src_p)))
    out = head + "".join(parts) + script
    # fail closed: no held back tender id may appear
    for r in rows:
        if passes(r, build.isoformat()) == "held" and r["tender_id"].lower() in out.lower():
            sys.exit("held back row leaked: abort")
    # build asserts: strings that must not print
    hits = {b: len(re.findall(re.escape(b), out, re.I)) for b in BANNED}
    if any(hits.values()):
        sys.exit("banned strings in tenders page: %s" % hits)
    for must, cnt in (("id=\"translation-note\"", 1),):
        if out.count(must) != cnt:
            sys.exit("T1 must appear exactly once")
    if out.count(S["b2"].replace("'", "&#x27;")) != 1:
        sys.exit("B2 must appear exactly once")
    # LEGAL-R48 assert 1 (widened, CCO-N115): no 'Original (' line, in any block, carries an English weight tail
    bad_re = re.compile(r"\(weight\b|\bweight:|\d\s*percent\b|\bpercent\)|\bpoints?\)|see the official notice|Formblatt Zuschlagskriterien in the tender", re.I)
    n_orig = 0
    for ln in re.findall(r'Original \([^)<]{1,40}\):[^<]*', out):
        n_orig += 1
        if bad_re.search(ln):
            sys.exit("English weight inside an Original line: " + ln[:160])
    if n_orig == 0:
        sys.exit("assert 1 found no Original lines, pattern broken")
    # Open now: 'Deadline dd.mm.yyyy.' and the Original line must not run together
    if re.search(r"Deadline \d{2}\.\d{2}\.\d{4}\.<span", out) or re.search(r"Deadline \d{2}\.\d{2}\.\d{4}\.Original", out):
        sys.exit("Deadline and Original run together")
    OUT.write_text(out, encoding="utf-8")
    held_ids = {r["tender_id"] for r in rows if passes(r, build.isoformat()) == "held"}
    picked = home_samples(shown, held_ids, build, out)
    for f in list(ROOT.glob("*.html")) + list(ROOT.glob("*/index.html")) + [ROOT / "players.json"]:
        txt = f.read_text(encoding="utf-8").lower()
        for hid in held_ids:
            if hid.lower() in txt:
                sys.exit("held back id %s in %s" % (hid, f))
    print("home samples", picked)
    print("variant %s; shown %d (vehicle %d, energy %d), open %d, held back N=%d; non-en rows %d, with T2 %d, T3 summary rows %d; banned hits %s" % (
        "method kept" if keep_method else "no method block", total, len(s1), len(s2), len(opens), n_held, n_nonen, n_t2, n_t3, hits))


if __name__ == "__main__":
    main()
