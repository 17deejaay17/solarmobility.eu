#!/usr/bin/env python3
"""Build tenders/index.html from website sheet rows (CTO-158, design CTO-R39).

Usage:
  python3 tools/build_tenders.py --csv URL_OR_PATH [--date dd.mm.yyyy] [--method] [--dry-run]
      Weekly and Action mode (CTO-199, from 9579153 / CTO-158). Reads the published CSV of tab Export of
      the website sheet: row 1 the meta row (#meta, held_n, cutoff, release, build_release, today), row 2
      the header, then ONLY rows that already pass (publish yes, verified, effective_from <= today). Held
      back rows never leave the sheet; N comes from the meta row. Every row is re-checked; any violation
      aborts with exit 1 and nothing written.
  python3 tools/build_tenders.py ROWS.json BUILD_DATE(dd.mm.yyyy) [--method] [--dry-run]
      Hand and dry run mode. ROWS.json is the full website sheet as row objects, read from outside the
      repo and never committed; the rule is applied here.

Release (LEGAL-R43, LEGAL-R55 (4), LEGAL-R57, LEGAL-R75): before build_release the held back rows show as
the date free line plus N blurred cards; from build_release on they are listed and line (a) takes its
cutoff from the data. Guard (LEGAL-R75 (1)): if the build date reaches the first working day of the
calendar quarter after the since date and held back rows are still not released, the line becomes the
cleared fallback '{N} newer notices, published since {since}, are not listed yet.' and the cards go.
--guard-only [--date dd.mm.yyyy] applies only that guard to the live page (used by the Action when the CSV
build fails). --dry-run prints the result and writes nothing. Unchanged output apart from the build date = nothing
written, so 'Last updated' stays the date of the last real change.
Python 3 standard library only.
"""
import clarity
import csv, html, io, json, re, sys, datetime, pathlib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "tenders" / "index.html"

CONFIG = {  # defaults for ROWS.json mode; CSV mode takes them from the meta row (sheet tab "Export config")
    "cutoff": "2026-11-30",          # CCO-F171: notices up to this date show at once
    "build_release": "2026-12-28",   # release build date Mo 28.12.2026 (LEGAL-R43, CTO-R89); from this date held back rows show
}

# Columns tab Export may hold (CTO-R39 PAGE NEEDS plus effective_from). Anything else aborts.
EXPORT_COLS = ["tender_id", "buyer", "country", "what_is_bought", "solar_in_spec", "solar_detail", "status",
               "deadline_or_opening", "official_notice", "source_url", "retrieved", "section", "contact",
               "contact_source", "how_to_use", "notice_date", "title_en", "solar_detail_en", "source_language",
               "effective_from"]
NEVER = ("publish", "verified_by", "visible_from", "notes")  # CTO-R39 NEVER IN REPO
MAX_DROP = 3  # abort if the list shrinks by more than this against the current page
ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
# Public holidays that can fall on a quarter start in Bavaria (Denis's place, Facts): 1 Jan, Easter Monday via computus.

# Strings. Cleared: LEGAL-R44, LEGAL-R46, LEGAL-R47, LEGAL-N40 (06.12.2026).
S = {
    "h1": "Public vehicle tenders: solar and energy scoring",  # LEGAL-R63 (1), cleared as written (was LEGAL-R44)
    "lead": "EU tender watch: public vehicle tenders that ask for solar or score energy use, each with its source.",  # LEGAL-R62 (2a)
    "meta": "EU tender watch for vehicle tenders that ask for solar on the vehicle or score energy use, fuel, CO2 or lifecycle cost. Each links to its source. No completeness guarantee.",  # LEGAL-R44 (2), (3)
    "tsrc": "Notices published up to 30 November 2026, from our weekly search of the sources listed in our <a href=\"#method\">method</a>. No completeness guarantee; the official notice is binding. English texts are partly our translations (see <a href=\"#translations\">note</a>).",  # LEGAL-R39 (a), method variant; pointer LEGAL-R69 (3)
    "tsrc_a1": "A selection of notices published up to 30 November 2026. No completeness guarantee; the official notice is binding. English texts are partly our translations (see <a href=\"#translations\">note</a>).",  # LEGAL-R67 (alternative via intro), Denis 09.12.2026; pointer LEGAL-R69 (3)
    "t1": "English titles and award criteria are our machine translations, with the original beneath; a title without an original is the notice's English title or our short description. Errors are possible; the official notice is binding.",  # LEGAL-R62 (2c)
    "t3": "Our summary: ",  # LEGAL-R46 (T3)
    "b2": "Our view: solar on the vehicle can lower energy and fuel use. Whether it earns points depends on how each tender measures the criterion, for example a standard test cycle or the bidder's own figures; check the tender documents.",  # LEGAL-R44 (B2)
    "method": "<b>Method:</b> every week we search TED, the EU's official journal for public tenders above the EU thresholds from all member states, and these national portals: BOAMP (France), Find a Tender (UK), oeffentlichevergabe.de (Germany) and Polish procurement portals; we also search the web, including trade press. "
              "We list a vehicle tender when its specification asks for solar on the vehicle, or when its published award criteria score energy use, fuel, CO2 or lifecycle cost; the criterion is shown as published, in English with the original wording beneath, with its weight where the notice gives one. "  # LEGAL-R44 (5) with LEGAL-R46 t4 ending
              "Notices below the EU thresholds therefore come mainly from those portals and from press reports. Each tender links to the source we read. Where that source is a press report, a company release or a tender aggregator rather than the official notice or the buyer's own page, the details are as reported there and may differ from the official notice, which is binding.",  # LEGAL-R41 (A)
    "sec1": "Solar on the vehicle in the tender or the delivered vehicles",  # LEGAL-R44 (6), CCO-N109 (2)
    "sec1_desc": "Tenders where PV on the bus or truck is required, scored or in the delivered spec.",
    "sec2": "Energy use in the award criteria: where solar can add benefit",  # LEGAL-R62 (2e)
    "held_n": "{n} newer notices, published since {since}, are held back and will be listed here with our next release.",  # LEGAL-R57 (2), LEGAL-R75 (2) date free form; {since} = day after the cutoff, generated
    "held_guard": "{n} newer notices, published since {since}, are not listed yet.",  # LEGAL-R75 (1) fallback from the guard date on
    "use_open": "OPEN. The award criteria score energy, fuel, CO2 or lifecycle cost; check the official notice for the deadline and the documents.",  # LEGAL-R44 (8)
    "use_awarded": "Awarded. The buyer scored energy, fuel, CO2 or lifecycle cost in this award; useful as a reference if it tenders again.",  # LEGAL-R44 (8), only where an award notice confirms the award
    "use_other": "Closed or status not confirmed. The award criteria score energy, fuel, CO2 or lifecycle cost; check the official notice for the status.",  # LEGAL-R44 (8)
    "sources": "Sources: TED (Tenders Electronic Daily), national procurement portals, buyers' own pages, tender aggregators, press reports and company press releases. Contacts are the buyers' procurement offices or platforms. Last updated: {build}.",  # LEGAL-R41 (B), method variant
    "sources_s1": "A selection from official notices and other public sources; the official notice is binding. Last updated: {build}.",  # LEGAL-R67 S3, Denis 09.12.2026
}

LANGS = {"pl": "Polish", "de": "German", "ro": "Romanian", "cs": "Czech", "fr": "French", "es": "Spanish",
         "bg": "Bulgarian", "it": "Italian", "nl": "Dutch"}
# T3 'Our summary: ' follows the V/F rule in texts(), no fixed list (CCO-N112).
BANNED = ("NOT FOUND", "unknown", "[open")  # case insensitive, asserted on every built file

# Tender alert sign up, plain HTML POST to Mailchimp (CTO-188, CTO-R63, LEGAL-R54, CCO-R185 v0.4): no script, no badge, nothing loaded from
# Mailchimp on page open; the POST is the only request and only on submit. Consent sentences A and B exactly as LEGAL-R54 (1) / LEGAL-F113.
CONSENT_VERSION = "v0.6-2026-12-09"  # hidden audience field CONSENTV; bump with every change of A or B (LEGAL-R54 (2))
MC_CONSENT_FIELD = "CONSENTV"  # tag confirmed CONSENTV [Denis, 09.12.2026]; must equal the merge tag shown next to "Consent version" in Mailchimp (Audience, Settings, Audience fields and *|MERGE|* tags)
# Consent version goes twice from these two constants: hidden input and query parameter of the action URL (Mailchimp help determine-webpage-signup-location, LEGAL-R80 (3) ii)
MC_ACTION = "https://solarmobility.us17.list-manage.com/subscribe/post?u=cb5909cc243aa5446466ce511&amp;id=6902724299&amp;f_id=001d18e1f0&amp;" + MC_CONSENT_FIELD + "=" + CONSENT_VERSION
MC_HONEYPOT = "b_cb5909cc243aa5446466ce511_6902724299"
CONSENT_A = ("Yes, send me the free Solar Mobility quarterly tender update by email, with short news about our own tender alerts and advisory. "
             "Sender: Denis Azhar Unternehmensberatung. You can withdraw any time via the link in every email or at info@dja-advisory.com. ")
CONSENT_B = ("Put me on the waitlist for paid ad hoc alerts; we email you once if and when they start. "
             "Sender: Denis Azhar Unternehmensberatung. You can withdraw any time at info@dja-advisory.com or via the unsubscribe link in any email from us. ")
OD_A = "The tender list in one email at the start of every quarter. First issue in early January 2027."
OD_B = "We plan paid ad hoc tender alerts from 2027, for businesses. Join the free waitlist and we email you once if and when they start."
# Closed tile intro exactly as cleared in LEGAL-R72 / LEGAL-N67 (only 'plan' for the paid alerts)
SHORT_INTRO = "Free quarterly tender update by email. We also plan paid ad hoc tender alerts from 2027; join the free waitlist and we email you once if and when they start."
# Collapsible tile (09.12.2026, Denis: "the tile is too big, can you make it extendable with dropdown?"): native details and summary, no script.
# Closed by default; the anchor span #alerts sits inside the details content, so a link to /tenders/#alerts opens it (browser fragment navigation)
# and scroll-margin-top from [id] keeps the tile below the sticky header. Consent A and B stay complete inside the form whenever the form is visible.
ALERTBOX = (
    '<section class="alertbox signup" aria-labelledby="alerts-h">'
    '<div class="sintro"><p class="eyebrow">Tender alerts</p><h2 id="alerts-h">Get solar vehicle tenders by email</h2>'
    '<p class="sshort">' + SHORT_INTRO + '</p>'
    '<div class="smore"><p>Public vehicle tenders that ask for solar on the vehicle or score energy use, fuel, CO2 or lifecycle cost, from our weekly search of the sources listed at the end of this page.</p>'
    '<ol class="slist"><li>Buyer, vehicle, deadline and the criterion as published</li><li>A source link for each entry; the official notice is binding</li><li>A short note on how to use it</li></ol>'
    '<p class="small muted">No completeness guarantee. The official notice is binding.</p></div></div>'
    '<details class="sdrop"><summary><span class="s-closed">Sign up</span><span class="s-open">Close</span></summary>'
    '<span class="sanchor" id="alerts"></span>'
    '<form class="sform" action="' + MC_ACTION + '" method="post" autocomplete="on">'
    '<div class="fld"><label for="mc-email">Work email</label><input type="email" id="mc-email" name="EMAIL" required autocomplete="email" placeholder="name@company.com"></div>'
    '<fieldset><legend>Choose one or both</legend>'
    '<div class="opt"><input type="checkbox" id="mc-a" name="group[10182][1]" value="1"><label for="mc-a">'
    '<span class="oh"><span class="ot">Quarterly update</span><span class="tag">Free</span></span>'
    '<span class="od">' + OD_A + '</span>'
    '<span class="oc">' + CONSENT_A + '<a href="../datenschutz/index.html#tender-update">Privacy policy</a></span></label></div>'
    '<div class="opt"><input type="checkbox" id="mc-b" name="group[10182][2]" value="2"><label for="mc-b">'
    '<span class="oh"><span class="ot">Ad hoc alerts</span><span class="tag">Waitlist</span></span>'
    '<span class="od">' + OD_B + '</span>'
    '<span class="oc">' + CONSENT_B + '<a href="../datenschutz/index.html#warteliste">Privacy policy</a></span></label></div>'
    '</fieldset>'
    '<input type="hidden" name="' + MC_CONSENT_FIELD + '" value="' + CONSENT_VERSION + '">'
    '<div class="hp" aria-hidden="true"><label>Leave this field empty <input type="text" name="' + MC_HONEYPOT + '" tabindex="-1" value="" autocomplete="off"></label></div>'
    '<p class="oc fline">By signing up you agree that our confirmation email tracks opens and clicks. <a href="../datenschutz/index.html#mailchimp">Privacy policy</a></p>'
    '<div class="srow"><button class="btn" type="submit">Sign up</button>'
    '<p class="small muted">We send one confirmation email. Nothing happens until you click the link in it.</p></div>'
    '</form></details></section>')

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
    return "show" if effective_from(r) <= build_iso else "held"


def effective_from(r):
    """CTO-R39 date rule, the same as column effective_from of tab Export: visible_from if set,
    else notice_date when it is on or before the cutoff, else the release build date."""
    vf = r.get("visible_from", "").strip()
    nd = r.get("notice_date", "").strip()
    if vf:
        return vf
    if ISO.fullmatch(nd) and nd <= CONFIG["cutoff"]:
        return nd
    return CONFIG["build_release"]


def long_date(iso):
    d = datetime.date.fromisoformat(iso)
    return "%d %s %d" % (d.day, d.strftime("%B"), d.year)


def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e_ = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e_ + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mo = (h + l - 7 * m + 114) // 31
    return datetime.date(y, mo, (h + l - 7 * m + 114) % 31 + 1)


def guard_date(since_iso):
    """LEGAL-R75 (1): first working day of the calendar quarter after the since date (Bavarian holidays
    that can fall there: 1 and 6 January, Good Friday, Easter Monday)."""
    d = datetime.date.fromisoformat(since_iso)
    q = (d.month - 1) // 3 + 1
    y, m = (d.year + 1, 1) if q == 4 else (d.year, 3 * q + 1)
    g = datetime.date(y, m, 1)
    ea = easter(y)
    hol = {datetime.date(y, 1, 1), datetime.date(y, 1, 6), ea - datetime.timedelta(days=2), ea + datetime.timedelta(days=1)}
    while g.weekday() >= 5 or g in hol:
        g += datetime.timedelta(days=1)
    return g


def fail(msg):
    sys.exit("ABORT, nothing written: " + msg)


def read_export(src):
    """Read the tab Export CSV (URL or file). Returns (meta dict, rows). Fails closed."""
    if re.match(r"https?://", src):
        if not src.startswith("https://docs.google.com/spreadsheets/"):
            fail("CSV URL is not a Google Sheets publish URL")
        with urllib.request.urlopen(src, timeout=60) as f:
            raw = f.read().decode("utf-8")
    else:
        raw = pathlib.Path(src).read_text(encoding="utf-8")
    if raw.lstrip().lower().startswith("<"):
        fail("CSV source returned HTML, not CSV (tab not published?)")
    rows = list(csv.reader(io.StringIO(raw)))
    if len(rows) < 2 or not rows[0] or rows[0][0] != "#meta":
        fail("meta row #meta missing in row 1")
    m = rows[0][1:]
    meta = {m[i].strip(): m[i + 1].strip() for i in range(0, len(m) - 1, 2) if m[i].strip()}
    for k in ("held_n", "cutoff", "build_release", "today"):
        if k not in meta:
            fail("meta key %s missing" % k)
    for k in ("cutoff", "build_release", "today"):
        if not ISO.fullmatch(meta[k]):
            fail("meta %s is not yyyy-mm-dd: %r" % (k, meta[k]))
    if meta["held_n"] and not meta["held_n"].isdigit():
        fail("meta held_n is not a number: %r" % meta["held_n"])
    head = [h.strip() for h in rows[1]]
    bad = [h for h in head if h and h not in EXPORT_COLS]
    if bad or any(h in head for h in NEVER):
        fail("tab Export holds columns outside the whitelist: %s" % bad)
    missing = [c for c in EXPORT_COLS if c not in head]
    if missing:
        fail("tab Export misses columns %s" % missing)
    data = []
    for r in rows[2:]:
        if not any(c.strip() for c in r):
            continue
        data.append({h: (r[i] if i < len(r) else "") for i, h in enumerate(head) if h})
    return meta, data


def recheck(rows, build_iso):
    """Every Export row must pass on its own: known section, ISO dates, effective_from <= build date."""
    for r in rows:
        tid = r.get("tender_id", "").strip()
        if not tid:
            fail("Export row without tender_id")
        if r.get("section") not in ("vehicle", "energy criteria"):
            fail("section %r of %s" % (r.get("section"), tid))
        eff, nd = r.get("effective_from", "").strip(), r.get("notice_date", "").strip()
        if not ISO.fullmatch(eff):
            fail("effective_from of %s is not yyyy-mm-dd" % tid)
        if eff > build_iso:
            fail("%s has effective_from %s after the build date %s" % (tid, eff, build_iso))
        if not ((ISO.fullmatch(nd) and nd <= CONFIG["cutoff"]) or eff <= build_iso):
            fail("%s fails the date rule" % tid)


def opt(name):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 >= len(sys.argv):
            fail("%s needs a value" % name)
        return sys.argv[i + 1]
    return None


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
                parts.append('<a href="%s" rel="noopener" target="_blank">%s</a>%s' % (e(u.group(1)), e(re.sub(r"^https?://(www\.)?", "", u.group(1)).rstrip("/")), e(u.group(2) or "")))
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
    src_html = '<p><a href="%s" rel="noopener" target="_blank">%s</a>, retrieved %s</p>' % (e(src), e(domain(src)), e(r.get("retrieved", "")))
    if notice:
        src_html += '<p class="n">Notice: %s</p>' % e(notice)
    country = COUNTRIES.get(r["country"].strip(), r["country"].strip())
    return ('<article class="tender%s" id="%s" data-open="%s"><div class="top"><div><h3>%s</h3>%s<p class="buyer">%s · %s</p></div><span class="badge%s">%s</span></div>\n'
            '<div class="facts">\n'
            '<div><p class="k">%s</p><p>%s</p>%s</div>\n'
            '<div><p class="k">Status and deadline</p><p>%s</p></div>\n'
            '<div><p class="k">Source</p>%s</div>\n'
            '<div><p class="k">Contact</p><p>%s</p></div>\n'
            '</div>\n<p class="use">%s</p>\n</article>') % (
        " open" if key == "open" else "", tid, "1" if key == "open" else "0", e(t["title"]), orig_line(t["title_orig"], t["lang"]),
        e(r["buyer"]), e(country), " b-open" if key == "open" else "", e(badge),
        e(spec[0]), e(spec[1]), orig_line(strip_weight(t["detail_orig"])[0], t["lang"]), e(sd), src_html, contact_html(r), e(use))


def sort_key(r, build):
    key, _ = state(r, build)
    dl = first_date(r.get("deadline_or_opening")) or datetime.date(1900, 1, 1)
    nd = r.get("notice_date") or ""
    return (0 if key == "open" else 1, dl.toordinal() if key == "open" else -int(nd.replace("-", "") or 0))


def guard_only():
    """LEGAL-R75 (1) safety net when the CSV build cannot run (sheet or CSV down): reads the live page, and from the
    guard date on replaces a date free 'next release' line with the cleared fallback and drops the cards. Nothing else."""
    d = opt("--date")
    build = datetime.datetime.strptime(d, "%d.%m.%Y").date() if d else datetime.date.today()
    old = OUT.read_text(encoding="utf-8")
    m = re.search(r'<div class="heldstack" style="--n:\d+"><p class="heldline">(\d+) newer notices, published since (\d{1,2} [A-Z][a-z]+ \d{4}), are held back and will be listed here with our next release\.</p><div class="hcards" aria-hidden="true">.*?</div></div>\n', old, re.S)
    if not m:
        print("guard: no date free held back line on the page, nothing to do")
        return
    since_iso = datetime.datetime.strptime(m.group(2), "%d %B %Y").date().isoformat()
    g = guard_date(since_iso)
    if build < g:
        print("guard: %s before guard date %s, nothing to do" % (build.strftime("%d.%m.%Y"), g.strftime("%d.%m.%Y")))
        return
    new = '<div class="heldstack" style="--n:0"><p class="heldline">%s</p></div>\n' % e(S["held_guard"].format(n=int(m.group(1)), since=m.group(2)))
    out = old[:m.start()] + new + old[m.end():]
    if "with our next release" in out or 'class="hc"' in out:
        fail("guard: old line or cards left")
    if "--dry-run" in sys.argv:
        print("guard: dry run, would set the fallback line (guard date %s)" % g.strftime("%d.%m.%Y"))
        return
    OUT.write_text(out, encoding="utf-8")
    print("guard: fallback line set (guard date %s)" % g.strftime("%d.%m.%Y"))


def main():
    if "--guard-only" in sys.argv:
        return guard_only()
    keep_method = "--method" in sys.argv
    dry = "--dry-run" in sys.argv
    csv_src = opt("--csv")
    if csv_src:
        meta, rows = read_export(csv_src)
        for k in ("cutoff", "build_release"):
            CONFIG[k] = meta[k]
        d = opt("--date")
        build = datetime.datetime.strptime(d, "%d.%m.%Y").date() if d else datetime.date.fromisoformat(meta["today"])
        if build.isoformat() != meta["today"]:
            fail("build date %s differs from the sheet date %s (tab Export was evaluated for another day)" % (build, meta["today"]))
        build_s = build.strftime("%d.%m.%Y")
        recheck(rows, build.isoformat())
        shown, n_held, all_rows = rows, int(meta["held_n"] or 0), []
    else:
        args = [a for a in sys.argv[1:] if not a.startswith("--")]
        if opt("--build-release"):  # test hook for ROWS.json mode only (guard and release dry runs)
            CONFIG["build_release"] = opt("--build-release")
            args = [a for a in args if a != CONFIG["build_release"]]
        all_rows = json.load(open(args[0], encoding="utf-8"))
        build_s = args[1]
        build = datetime.datetime.strptime(build_s, "%d.%m.%Y").date()
        shown, n_held = [], 0
        for r in all_rows:
            p = passes(r, build.isoformat())
            if p == "show":
                shown.append(r)
            elif p == "held":
                n_held += 1
    released = build.isoformat() >= CONFIG["build_release"]
    if released:
        # LEGAL-R43 (2): after the release build line (a) takes its cutoff from the data; rows still held
        # (a later notice set) keep the date free line with their own since date
        nds = [r["notice_date"].strip() for r in shown if ISO.fullmatch(r.get("notice_date", "").strip())]
        cutoff_iso = max(nds + [CONFIG["cutoff"]])
    else:
        cutoff_iso = CONFIG["cutoff"]
    since_iso = (datetime.date.fromisoformat(cutoff_iso) + datetime.timedelta(days=1)).isoformat()
    guard = guard_date(since_iso)
    guarded = n_held > 0 and build >= guard
    old = OUT.read_text(encoding="utf-8")
    n_prev = old.count('<article class="tender')
    if len(shown) < n_prev - MAX_DROP:
        fail("list would shrink from %d to %d rows (more than %d)" % (n_prev, len(shown), MAX_DROP))
    stats = row_checks(shown)
    out = render(shown, build, build_s, n_held, cutoff_iso, since_iso, guarded, keep_method, old)
    asserts(out, shown, all_rows, build, n_held, since_iso, guarded)
    s1 = [r for r in shown if r["section"] == "vehicle"]
    summary = "build %s; shown %d (vehicle %d, energy %d), open %d, held back N=%d; cutoff %s; released %s; guard %s%s; non-en rows %d, with T2 %d, T3 summary rows %d" % (
        build_s, len(shown), len(s1), len(shown) - len(s1), sum(1 for r in shown if state(r, build)[0] == "open"), n_held,
        cutoff_iso, "yes" if released else "no", guard.strftime("%d.%m.%Y"), " ACTIVE" if guarded else "", *stats)
    m = re.search(r"BUILD='([0-9.]+)'", old)
    same = out == old or (m and render(shown, build, m.group(1), n_held, cutoff_iso, since_iso, guarded, keep_method, old) == old)
    if same:
        print("unchanged, nothing written; " + summary)
        return
    if dry:
        print("dry run, nothing written (would change); " + summary)
        return
    OUT.write_text(out, encoding="utf-8")
    if all_rows:
        held_ids = {r["tender_id"] for r in all_rows if passes(r, build.isoformat()) == "held"}
        for f in list(ROOT.glob("*.html")) + list(ROOT.glob("*/index.html")) + [ROOT / "companies.json"]:
            txt = f.read_text(encoding="utf-8").lower()
            for hid in held_ids:
                if hid.lower() in txt:
                    sys.exit("held back id %s in %s" % (hid, f))
    print("written; " + summary)


def row_checks(shown):
    ids = [r["tender_id"] for r in shown]
    if len(ids) != len(set(ids)):
        fail("duplicate tender_id")
    # LEGAL-R46 t3: every shown row with a source language other than English shows T2 (original line) or T3 (Our summary)
    n_t2 = n_t3 = n_nonen = 0
    for r in shown:
        t = texts(r)
        if t["nonen"]:
            n_nonen += 1
            if not (t["title_orig"] or t["detail_orig"] or t["summary"]):
                fail("translation assert failed for " + r["tender_id"])
            if t["title_orig"] or t["detail_orig"]:
                n_t2 += 1
            if not LANGS.get(t["lang"]):
                fail("unknown source language for " + r["tender_id"])
        if t["summary"]:
            n_t3 += 1
        # LEGAL-R48 assert 2: every weight stripped from the original line stands in the English Scored line of the row
        if t["detail_orig"]:
            for w in strip_weight(t["detail_orig"])[1]:
                if w.lower() not in t["detail"].lower():
                    fail("stripped weight %s not in Scored line of %s" % (w, r["tender_id"]))
    return n_nonen, n_t2, n_t3


def render(shown, build, build_s, n_held, cutoff_iso, since_iso, guarded, keep_method, tpl):
    s1 = [r for r in shown if r["section"] == "vehicle"]
    s2 = sorted([r for r in shown if r["section"] == "energy criteria"], key=lambda r: sort_key(r, build))
    head_end = tpl.index('<div class="page-head">')
    script_start = tpl.index("<script>\n(function(){")
    head = tpl[:head_end]
    script = tpl[script_start:]
    head = re.sub(r'(<meta content=")[^"]*(" name="description"/>)', lambda m: m.group(1) + e(S["meta"]) + m.group(2), head)
    head = re.sub(r'(<meta content=")[^"]*(" property="og:description"/>)', lambda m: m.group(1) + e(S["meta"]) + m.group(2), head)
    script = re.sub(r"BUILD='[0-9.]+'", "BUILD='%s'" % build_s, script)
    total = len(shown)
    cut = long_date(cutoff_iso)
    parts = [
        '<div class="page-head"><p class="eyebrow">Tenders</p>\n<h1>%s</h1>\n<p class="lead">%s</p>\n' % (e(S["h1"]), e(S["lead"])),
        '</div>\n',  # 'Talk to us' button in the page head removed (CCO-R247 F)
    ]
    # line (a) with the generated cutoff (LEGAL-R43 (2)); T1 sits in the end block (LEGAL-R69 (1))
    parts.append('<p class="tsrc">%s</p>\n' % (S["tsrc"] if keep_method else S["tsrc_a1"]).replace("30 November 2026", cut))
    if keep_method:
        parts.append('<div class="method" id="method"><p>%s</p></div>\n' % S["method"])
        parts.append('<div class="method" id="b2"><p>%s</p></div>\n' % e(S["b2"]))
    # Held back block (CTO-192, LEGAL-R55 (1), (2), LEGAL-R57, LEGAL-R75): only the count and the generated since date reach
    # the page; hidden at 0. Before the guard date: date free line plus N empty aria-hidden cards. From the guard date: the
    # fallback line alone, no card (LEGAL-R75 (1): drop any card pointing to a release).
    if n_held > 0:
        since = long_date(since_iso)
        if guarded:
            parts.append('<div class="heldstack" style="--n:0"><p class="heldline">%s</p></div>\n' % e(S["held_guard"].format(n=n_held, since=since)))
        else:
            bars = "".join('<i class="%s"></i>' % c for c in ("tg", "l1", "l2", "l3", "l4", "l5", "bt"))
            parts.append('<div class="heldstack" style="--n:%d"><p class="heldline">%s</p><div class="hcards" aria-hidden="true">%s</div></div>\n' % (
                n_held, e(S["held_n"].format(n=n_held, since=since)),
                "".join('<div class="hc" style="--i:%d">%s</div>' % (i, bars) for i in range(n_held))))
    parts.append(ALERTBOX + "\n")
    parts.append('<div class="fnote"><p id="fnote-text" aria-live="polite">Showing %d listed tenders, open and closed.</p><button type="button" class="btn ghost" id="ftoggle" hidden></button></div>\n' % total)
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
    parts.append('<div class="notes">\n<p>Information only, no guarantee. The official notice is binding; check deadlines there.</p>\n<p id="translations">%s</p>\n<p%s>%s</p>\n<p>Know a tender we missed? Write to <a class="nobr" href="mailto:info@solarmobility.eu?subject=Tender%%20tip">info@solarmobility.eu</a>.</p>\n</div>\n</div>\n' % (e(S["t1"]), "" if keep_method else ' id="sources"', e(src_p)))
    return head + "".join(parts) + clarity.TENDERS_BLOCK + script  # 'Where we help', two cards at the page end (CCO-R247 F)


def asserts(out, shown, all_rows, build, n_held, since_iso, guarded):
    """Fail closed before anything is written."""
    for r in all_rows:  # ROWS.json mode: no held back id or buyer may appear
        if passes(r, build.isoformat()) == "held" and r["tender_id"].lower() in out.lower():
            fail("held back row leaked")
    shown_buyers = {r["buyer"].lower() for r in shown}
    for r in all_rows:
        if passes(r, build.isoformat()) == "held" and r["buyer"].lower() not in shown_buyers and r["buyer"].lower() in out.lower():
            fail("held back buyer leaked")
    hits = {b: len(re.findall(re.escape(b), out, re.I)) for b in BANNED}
    if any(hits.values()):
        fail("banned strings in tenders page: %s" % hits)
    if 'class="opennow"' in out:
        fail("Open now preview block must be gone")
    body = out.split("<script>")[0].split("</style>")[-1]
    m_st = re.search(r'<div class="heldstack".*?</div>\n', out, re.S)
    since = long_date(since_iso)
    # LEGAL-R55 (4), LEGAL-R75 (2): no state with rows shown and a line still promising them; no release date anywhere
    for bad in ("1 January 2027", "28 December", "They show here in full", "Get them by email on"):
        if bad in body:
            fail("release promise string %r on the page" % bad)
    if n_held > 0:
        if guarded:
            exp = S["held_guard"].format(n=n_held, since=since)
            if not m_st or '<p class="heldline">%s</p>' % e(exp) not in m_st.group(0) or "hcards" in m_st.group(0) or "with our next release" in body:
                fail("guard: fallback line LEGAL-R75 (1) without cards expected")
        else:
            m_st = re.search(r'<div class="heldstack".*?</div></div>\n', out, re.S)
            cards = re.findall(r'<div class="hc" style="--i:\d+">(.*?)</div>', m_st.group(0), re.S) if m_st else []
            if not m_st or len(cards) != n_held or any(re.sub(r"<i class=\"[a-z0-9]+\"></i>", "", c) for c in cards) or 'aria-hidden="true"' not in m_st.group(0):
                fail("stack must hold exactly n empty aria-hidden cards")
            exp = S["held_n"].format(n=n_held, since=since)
            if '<p class="heldline">%s</p>' % e(exp) not in out:
                fail("stack line must be the date free LEGAL-R57 string with the generated since date")
    elif m_st or "heldstack" in body:
        fail("held back block must be hidden at 0")
    if out.count('id="translations"') != 1 or out.count(e(S["t1"])) != 1 or "translation-note" in out:
        fail("translation note must appear exactly once as id translations")
    if out.count('href="#translations"') != 1 or out.count("English texts are partly our translations (see ") != 1:
        fail("translation pointer sentence must appear once and link to #translations")
    if out.index('id="translations"') > out.index("Last updated:"):
        fail("translation note must sit above the Sources paragraph")
    if out.count(S["b2"].replace("'", "&#x27;")) != 1:
        fail("B2 must appear exactly once")
    bad_re = re.compile(r"\(weight\b|\bweight:|\d\s*percent\b|\bpercent\)|\bpoints?\)|see the official notice|Formblatt Zuschlagskriterien in the tender", re.I)
    n_orig = 0
    for ln in re.findall(r'Original \([^)<]{1,40}\):[^<]*', out):
        n_orig += 1
        if bad_re.search(ln):
            fail("English weight inside an Original line: " + ln[:160])
    if n_orig == 0:
        fail("assert 1 found no Original lines, pattern broken")
    if re.search(r"Deadline \d{2}\.\d{2}\.\d{4}\.<span", out) or re.search(r"Deadline \d{2}\.\d{2}\.\d{4}\.Original", out):
        fail("Deadline and Original run together")
    if re.search(r'target="_blank" rel=', out):
        fail("link attribute order must be rel, then target (as external_links.py leaves the page)")


if __name__ == "__main__":
    main()
