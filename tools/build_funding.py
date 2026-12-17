#!/usr/bin/env python3
"""Build funding/index.html from verified rows of tab Funding of the ViPV Ledger (CTO-203, CCO-121).

Usage: python3 tools/build_funding.py ROWS.json BUILD_DATE(dd.mm.yyyy) [--signup-action URL --signup-honeypot NAME --confirm-tracking on|off]
       python3 tools/build_funding.py ROWS.json BUILD_DATE --preview --out PATH   (preview only, never live)

LIVE build (default, writes funding/index.html) refuses unless LEGAL-R89 holds: every card has its own single
check date dd.mm.yyyy within 30 days (no date range as fallback, no placeholder).
Horizon rule (CTO-214, LEGAL-R101): an Upcoming section 1 card whose single opening date is on or before the build
date builds as Open only when its checked date equals the build date and its row carries portal_status "open"
(the person who checked the official portal that day saw it open for submission); "forthcoming" keeps Upcoming.
Once the opening date has passed, the live build refuses such a card without a check that day, so the page never
says "opens <past date>": the row then needs a new opening date or a badge_note. Other Open cards are unchanged:
Open with a single check date within 30 days (LEGAL-R89 (ii)). The 30 day rule is a build rule
only (LEGAL-N90), it is not page text; the country list assert fell away with LEGAL-R94. PREVIEW build (--preview, needs --out elsewhere than funding/index.html) fills a
missing single date with the last day of the range, marks it, and shows an unconnected
sign up box; it carries noindex and refuses the live path. No PREVIEW ONLY sign or banner anywhere [Denis, 11.12.2026]; the live build refuses any preview marker.

ROWS.json (kept outside the repo, never committed) lists the entries of the current funding alert issue
(CCO-R224): one object per card with the card texts word for word. Page and mail carry the same set.
Fail closed: a row that is not review "verified", has a deadline before the build date or was last
checked more than 30 days ago stops the build (LEGAL-R87 conditions (a), (b)).
The sign up box is only rendered when both --signup-action and --signup-honeypot are given, i.e. at go live
together with the LEGAL-R88 Datenschutz changes (LEGAL-R87 (e), LEGAL-N82). Python 3 standard library only.
No script and no external request on the page.
"""
import html, json, re, sys, datetime, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "funding" / "index.html"
TPL = ROOT / "tenders" / "index.html"
e = lambda s: html.escape(s or "", quote=True)

# Strings. Source: DRAFT copy 1zeidrYrNNZGY1T2L9K9qAjbsQhlLepW_V1a2bzG6jGU as amended per LEGAL-R87 (1) to (7).
S = {
    "title": "Public funding around solar on vehicles | Solar Mobility",  # [Denis, 10.12.2026], cleared LEGAL-R89
    "desc": "Open public funding calls for buses, trucks and vans and for vehicle research with a potential solar link. Checked on official pages, updated every two weeks.",
    "eyebrow": "Funding",
    "h1": "Public funding around solar on vehicles",  # [Denis, 10.12.2026], cleared LEGAL-R89
    "lead": "Open and upcoming funding calls for buses, coaches, trucks and vans, and for vehicle research where solar on the vehicle may fit; each call's rules decide what is eligible.",  # final copy doc 1LKaR7TaWg8wgWpwcYAtSdBWG51Sndyli7DT-Ri8kcTA (LEGAL-R94, [Denis, 11.12.2026] "yes")
    "sec1": "Open calls", "sec1_intro": "Grants and research calls, sorted by deadline.",  # final copy section 4 intro
    "sec2": "Funding through public authorities", "sec2_intro": "Money that reaches buyers through regions and local authorities. The recipients are the authorities named on each card; the money can lead to bus or vehicle tenders later.",  # (2)
    "watch_h": "Coming soon",
    "watch": "Announced but not yet published: a new Polish programme for zero emission public transport (NFOŚiGW, planned for the turn of the year). Once the official call text is out, we plan to post a card.",  # final copy section 6
    "notes0": "Every call listed here was checked on its official page.",  # final copy section 8
    "notes1": "Information only. A selection from our fortnightly search of the sources named under How we check, not a complete list; we give no guarantee of completeness or accuracy. The official call text is binding; check deadlines and conditions there. Texts are our English summaries of the official pages. This page does not assess whether you or your organisation are eligible and is not advice.",  # (7) verbatim
    "how_h": "How we check",
    "how": "We list a call only after reading it on the programme owner's page or an official national page; each card shows the date of that check.",  # final copy section 7, page footer below Notes [Denis, 11.12.2026]
    "notes2": "Sources: programme owners' pages and official national pages. Charging infrastructure is not covered. Last update: {build}.",
}
BADGE = {"Open": "Open", "Upcoming": "Upcoming", "Rolling": "Rolling", "Allocated": "Allocated"}

# Sign up box, LEGAL-R88 (1), (2); hidden consent version stored per contact.
CONSENT_VERSION = "f1.0-2026-12-10"
# f1.0-2026-12-10 = consent text (LEGAL-R88 (1)) plus form line (LEGAL-R88 (2), state "on"); any change of either text gets a new version (LEGAL-R99 (4)).
MC_CONSENT_FIELD = "CONSENTV"
CONSENT = ("Yes, send me the free Solar Mobility funding alert by email every two weeks, with short news about our own tender alerts and advisory. "
           "Sender: Denis Azhar Unternehmensberatung. You can withdraw any time via the link in every email or at info@dja-advisory.com. ")
FORMLINE = "By signing up you agree that our confirmation email tracks opens and clicks. "


def signup_box(action, honeypot, tracking="off"):
    # tracking: state of open and click tracking in the confirmation mail of audience CTO-F40 (LEGAL-R95 (7)).
    # "on": LEGAL-R88 (2) form line stands and Datenschutz must name the funding confirmation mail; "off": no form line. Exactly one state is live.
    if not (action and honeypot):
        return ""
    assert tracking in ("on", "off")
    act = e(action) + ("&amp;" if "?" in action else "?") + MC_CONSENT_FIELD + "=" + CONSENT_VERSION
    return ('<section class="alertbox signup" aria-labelledby="alerts-h"><div class="sintro"><p class="eyebrow">Funding alert</p>'
            '<h2 id="alerts-h">Get new calls by email</h2><p class="sshort">Free, every two weeks: new and changed calls and upcoming deadlines.</p></div>'
            '<details class="sdrop"><summary><span class="s-closed">Sign up</span><span class="s-open">Close</span></summary>'
            '<span class="sanchor" id="alerts"></span>'
            '<form class="sform" action="' + act + '" method="post" autocomplete="on">'
            '<div class="fld"><label for="mc-email">Work email</label><input type="email" id="mc-email" name="EMAIL" required autocomplete="email" placeholder="name@company.com"></div>'
            '<div class="opt"><input type="checkbox" id="mc-f" name="CONSENT" value="1" required><label for="mc-f"><span class="oc">' + CONSENT +
            '<a href="../datenschutz/index.html#funding-alert">Privacy policy</a></span></label></div>'
            '<input type="hidden" name="' + MC_CONSENT_FIELD + '" value="' + CONSENT_VERSION + '">'
            '<div class="hp" aria-hidden="true"><label>Leave this field empty <input type="text" name="' + e(honeypot) + '" tabindex="-1" value="" autocomplete="off"></label></div>' +
            (('<p class="oc fline">' + FORMLINE + '<a href="../datenschutz/index.html#mailchimp">Privacy policy</a></p>') if tracking == "on" else '') +
            '<div class="srow"><button class="btn" type="submit">Get the free funding alert</button>'
            '<p class="small muted">We send one confirmation email. You get no funding alert until you click the link in it.</p></div></form></details></section>')


def d(s):
    m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", s or "")
    return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None


def domain(u):
    m = re.match(r"https?://(?:www\.)?([^/]+)", u or "")
    return m.group(1) if m else u


def contact_html(c):
    c = (c or "").strip()
    if not c:
        return "Via the call page"
    m = re.match(r"^(\S+@\S+)(\s.*)?$", c)
    if m:
        return '<a href="mailto:%s">%s</a>%s' % (e(m.group(1)), e(m.group(1)), e(m.group(2) or ""))
    return e(c)


PV_STYLE = ("<style>.pvbar{position:sticky;top:0;z-index:99;background:#b00020;color:#fff;font:600 14px/1.4 system-ui,sans-serif;padding:8px 12px;text-align:center}"
            "mark.pv{background:#ffe08a;color:#2b1f45;padding:0 4px;border-radius:3px}.pvtag{display:inline-block;background:#ffe08a;color:#2b1f45;font:600 12px system-ui,sans-serif;padding:2px 6px;border-radius:3px;margin-left:6px}</style>")
DLDATE = re.compile(r"\d{2}\.\d{2}\.\d{4}(?:, \d{2}:\d{2} [A-Za-z]+ time)?")
SINGLE = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")


def card(r, build, gold, preview=False):
    sec1 = r["section"] == 1
    b = BADGE[r["badge"]]
    if r["badge"] == "Upcoming":
        b += " (%s)" % (r.get("badge_note") or "opens " + r["opens"])
    cid = "f-" + re.sub(r"[^a-z0-9-]", "-", r["id"].lower())
    if sec1:
        period = ("Opens and deadline", None)
        who = "Who can apply (as published)"
    else:
        period = (r["period_label"], r["period"])
        who = "Recipients (as published)"
    use = r["use"][:1].upper() + r["use"][1:]
    # style pass 1 (CCO-N206): only the deadline date (with its time and zone) after the '·' is bold, rest of the line stays regular
    period_html = (e(r["opens"]) + " · " + DLDATE.sub(lambda m: "<b>%s</b>" % m.group(0), e(r["deadline"]))) if sec1 else e(period[1])
    chk = e(r["checked"])
    if preview and not SINGLE.match(r["checked"]):  # preview only: last day of the range as illustrative single date
        chk = '<mark class="pv">%s</mark><span class="pvtag">PREVIEW ONLY: date does not exist yet, was %s</span>' % (e(max(re.findall(r"\d{2}\.\d{2}\.\d{4}", r["checked"]), key=d)), e(r["checked"]))
    btn = ""
    if sec1 and r["badge"] in ("Open", "Upcoming", "Rolling"):
        btn = '\n<a class="btn ghost sm" href="mailto:info@solarmobility.eu?subject=%s">Need help with an application? Talk to us</a>' % e("Funding: " + r["name"]).replace(" ", "%20").replace("&#x27;", "%27")
    return ('<article class="tender%s" id="%s"><div class="top"><div><h3>%s</h3><p class="buyer">%s · %s</p></div><span class="badge b-%s">%s</span></div>\n'
            '<div class="facts">\n<div><p class="k">What it funds</p><p>%s</p></div>\n<div><p class="k">%s</p><p>%s</p></div>\n'
            '<div><p class="k">%s</p><p>%s</p></div>\n<div><p class="k">Budget (as published)</p><p>%s</p></div>\n'
            '<div><p class="k">Source</p><p><a href="%s" target="_blank" rel="noopener">%s</a>, checked %s</p></div>\n'
            '<div><p class="k">Contact</p><p>%s</p></div>\n</div>\n<p class="use">%s</p>%s\n</article>') % (
        " open" if gold else "", cid, e(r["name"]), e(r["owner"]), e(r["country"]), r["badge"].lower(), e(b),
        e(r["funds"]), who, e(r["who"]), period[0], period_html, e(r["budget"]),
        e(r["source"]), e(domain(r["source"])), chk, contact_html(r.get("contact")), e(use), btn)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {}
    preview = "--preview" in sys.argv
    for i, a in enumerate(sys.argv):
        if a in ("--signup-action", "--signup-honeypot", "--out", "--confirm-tracking"):
            opt[a] = sys.argv[i + 1]
            args = [x for x in args if x != sys.argv[i + 1]]
    rows = json.load(open(args[0], encoding="utf-8"))
    build_s = args[1]
    build = datetime.datetime.strptime(build_s, "%d.%m.%Y").date()
    out_path = pathlib.Path(opt["--out"]) if "--out" in opt else OUT
    if preview and out_path.resolve() == OUT.resolve():
        sys.exit("preview must not write the live path funding/index.html")
    if not preview and "--out" in opt:
        sys.exit("--out only with --preview")
    for r in rows:  # date driven badge (CTO-214, LEGAL-R101 (3)): applies only to a section 1 card that is Upcoming with a single opening date and no badge_note
        if not (r["section"] == 1 and r["badge"] == "Upcoming" and not r.get("badge_note") and SINGLE.match(r.get("opens") or "") and d(r["opens"]) <= build):
            continue
        checked_today = SINGLE.match(r.get("checked") or "") and d(r["checked"]) == build
        status = (r.get("portal_status") or "").strip().lower()
        if checked_today and status == "open":  # a person saw 'Open for submission' on the official portal on the build day and recorded it
            r["badge"] = "Open"
            print("badge Upcoming -> Open (opening date %s reached, portal checked open %s): %s" % (r["opens"], r["checked"], r["id"]))
        elif checked_today and status == "forthcoming":
            if d(r["opens"]) < build and not preview:  # 'opens <past date>' would be untrue: new date or a badge_note first
                sys.exit("LIVE REFUSED (LEGAL-R101 (3)): %s opening date %s passed and the portal still shows it forthcoming; set the new opening date or badge_note 'opening date to be confirmed'" % (r["id"], r["opens"]))
            print("badge stays Upcoming (portal checked forthcoming %s): %s" % (r["checked"], r["id"]))
        elif checked_today:
            sys.exit("REFUSED (CTO-214): %s checked %s but portal_status is %r; record open or forthcoming from the portal check" % (r["id"], r["checked"], status))
        elif d(r["opens"]) < build and not preview:  # no portal check today and the opening date already passed
            sys.exit("LIVE REFUSED (LEGAL-R101 (3)): %s opening date %s passed but no portal check on the build day (checked %s); check the portal and set checked and portal_status, or a new date or badge_note" % (r["id"], r["opens"], r.get("checked")))
        else:  # opening day without a portal check that day: stays Upcoming
            print("badge stays Upcoming (opening day %s, no portal check recorded on the build day, checked %s): %s" % (r["opens"], r.get("checked"), r["id"]))
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        sys.exit("duplicate id")
    undated = []
    for r in rows:  # LEGAL-R87 (a): verified, checked within 30 days, no deadline before build date
        if r.get("review") != "verified":
            sys.exit("not verified: " + r["id"])
        if not preview and not SINGLE.match(r["checked"]):  # LEGAL-R89 (ii): own single check date, no range fallback
            undated.append(r["id"])
        last = max(d(x) for x in re.findall(r"\d{2}\.\d{2}\.\d{4}", r["checked"]))
        if (build - last).days > 30 or last > build:
            sys.exit("checked date outside 30 days: " + r["id"])
        if r.get("deadline_iso") and r["deadline_iso"] < build.isoformat():
            sys.exit("deadline passed: " + r["id"])
        if r["badge"] == "Open" and r["section"] == 1 and (d(r["opens"]) or build) > build:
            sys.exit("badge Open before opening date: " + r["id"])
    if undated:
        sys.exit("LIVE REFUSED (LEGAL-R89): %d of %d cards lack their own single check date, no date range as fallback: %s" % (len(undated), len(rows), ", ".join(undated)))
    s1 = sorted([r for r in rows if r["section"] == 1], key=lambda r: r["deadline_iso"] or "9999")
    s2 = [r for r in rows if r["section"] == 2]
    opens = [r for r in s1 if r["badge"] == "Open" and r["deadline_iso"]]
    nearest = min(opens, key=lambda r: r["deadline_iso"]) if opens else None
    if preview:  # unconnected sign up box, shown so Denis sees the final page; never posts anywhere
        box = signup_box("#preview-only-not-connected", "preview_hp", opt.get("--confirm-tracking", "off")).replace('<form class="sform"', '<form class="sform" onsubmit="return false"', 1)
    else:
        if opt.get("--signup-action") and opt.get("--confirm-tracking") not in ("on", "off"):
            sys.exit("go live switch needs --confirm-tracking on|off (state of open and click tracking in the funding confirmation mail, LEGAL-R95 (7)); exactly one state")
        box = signup_box(opt.get("--signup-action"), opt.get("--signup-honeypot"), opt.get("--confirm-tracking", "off"))
    assert "Austria" not in S["watch"]

    tpl = TPL.read_text(encoding="utf-8")
    head = tpl[:tpl.index('<div class="page-head">')]
    head = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % e(S["title"]), head, flags=re.S)
    head = re.sub(r'(<meta content=")[^"]*(" name="description"/>)', lambda m: m.group(1) + e(S["desc"]) + m.group(2), head)
    head = re.sub(r'(<meta content=")[^"]*(" property="og:description"/>)', lambda m: m.group(1) + e(S["desc"]) + m.group(2), head)
    head = re.sub(r'(<meta content=")[^"]*(" property="og:title"/>)', lambda m: m.group(1) + e(S["title"]) + m.group(2), head)
    head = head.replace("https://solarmobility.eu/tenders/", "https://solarmobility.eu/funding/")
    head = head.replace('"name":"Tenders"', '"name":"Funding"')
    head = head.replace('<a aria-current="page" href="../tenders/index.html">Tenders</a>', '<a href="../tenders/index.html">Tenders</a>')
    head = head.replace('<a href="../funding/index.html">Funding</a>', '<a aria-current="page" href="../funding/index.html">Funding</a>')
    foot = tpl[tpl.index("</main>"):]
    parts = ['<div class="page-head"><p class="eyebrow">%s</p>\n<h1>%s</h1>\n<p class="lead">%s</p>\n' % (
        e(S["eyebrow"]), e(S["h1"]), e(S["lead"]))]
    # hero: lead only; the sign up button row is removed [Denis, 11.12.2026: "remove this"]; the reader reaches the sign up through the box below the head
    parts.append('</div>\n')
    parts.append(box + "\n")  # same position as /tenders/: directly below the page head, above the lists
    if nearest:
        parts.append('<div class="opennow"><span class="tagg">Closing next</span><p><b>%s</b> (%s): %s. Deadline %s. <a href="#f-%s">Go to this call</a></p></div>\n' % (
            e(nearest["name"]), e(nearest["country"]), e(nearest["oneline"]), e(nearest["deadline"]), re.sub(r"[^a-z0-9-]", "-", nearest["id"].lower())))
    parts.append('<div id="flist">')
    parts.append('<div class="tsection"><h2 class="h2s">%s <span class="muted cnt" style="font-size:18px">(%d)</span></h2><p class="muted">%s</p>' % (e(S["sec1"]), len(s1), e(S["sec1_intro"])))
    parts.append("".join(card(r, build, r is nearest, preview) for r in s1) + "</div>\n")
    parts.append('<div class="tsection"><h2 class="h2s">%s <span class="muted cnt" style="font-size:18px">(%d)</span></h2><p class="muted">%s</p>' % (e(S["sec2"]), len(s2), e(S["sec2_intro"])))
    parts.append("".join(card(r, build, False, preview) for r in s2) + "</div>\n")
    parts.append('<div class="tsection"><h2 class="h2s">%s</h2><p class="muted">%s</p></div>\n</div>\n' % (e(S["watch_h"]), e(S["watch"])))
    parts.append('<div class="notes">\n<p>%s</p>\n<p>%s</p>\n<p>%s</p>\n<p>Know a call we missed? Write to <a class="nobr" href="mailto:info@solarmobility.eu?subject=Funding%%20tip">info@solarmobility.eu</a>.</p>\n</div>\n' % (
        e(S["notes0"]), e(S["notes1"]), e(S["notes2"].format(build=build_s))))
    parts.append('<div class="notes" id="how"><p><b>%s.</b> %s</p></div>\n</div>\n' % (e(S["how_h"]), e(S["how"])))  # page footer block, below the Notes (LEGAL-R94)
    out = head + "".join(parts) + foot
    out = out.replace("</head>", "<style>.tender .badge{white-space:normal;max-width:100%}"
                      ".alertbox.signup{margin-bottom:28px}.sform .opt label{row-gap:0}"  # same bottom gap as the tile on /tenders/ (heldback+alertbox rule), so Closing next does not touch the tile
                      ".tender .facts p b{font-weight:700;color:#1A1530}"  # style pass 1 (CCO-N206): deadline weight
                      ".tender .badge.b-open{background:#2B1F45;color:#FAF8F5}.tender .badge.b-upcoming{background:#D9A82B;color:#2B1F45}"  # style pass 2 (CCO-N206, palette CCO-R43): one colour per status
                      ".tender .badge.b-rolling{background:#D9D1EE;color:#2B1F45}.tender .badge.b-allocated{background:transparent;color:#46366B;border:1px solid #46366B;padding:2px 9px}</style></head>", 1)  # long Upcoming badges wrap at 390 px
    if preview:
        out = out.replace("</head>", '<meta name="robots" content="noindex"/>' + PV_STYLE + "</head>", 1)
    # asserts: no script, no external request, no mailchimp unless the box is live, counts, charging out, no eligibility verdict words
    body = out[out.index("<main"):]
    if "<script" in body:
        sys.exit("script in body")
    if re.search(r'\bsrc="https?://|url\(https?://|<link[^>]+href="https?://(?!solarmobility\.eu)', out):
        sys.exit("external request on page load")
    if not re.search(r'<div class="notes">(?:(?!</div>).)*Know a call we missed.*?</div>\n<div class="notes" id="how">', body, re.S) or body.count('id="how"') != 1:
        sys.exit("How we check footer block must sit directly below the Notes")
    if re.search(r"eight countries|sources named under How we check\b.*countries", body, re.I) or re.search(r"within 30 days", re.sub(r'<section class="alertbox signup".*?</section>', "", body, flags=re.S), re.I):
        sys.exit("country list or 30 day wording on page text (LEGAL-N90, LEGAL-R94)")
    if not preview and re.search(r"PREVIEW|preview-only|pvbar|pvtag|class=\"pv|noindex", out, re.I):
        sys.exit("preview marker in live build")
    if not box and re.search(r"mailchimp|list-manage|signup|id=\"alerts\"", body, re.I):
        sys.exit("sign up box must be hidden")
    if 'href="#alerts"' in body or 'class="actions"' in body.split('<div id="flist">')[0]:
        sys.exit("hero button row removed [Denis, 11.12.2026]")
    if body.count('class="tender') != len(rows) or body.count("<article") != len(rows):
        sys.exit("card count mismatch")
    if body.count("tender open") != (1 if nearest else 0):
        sys.exit("gold frame on exactly the Open now card")
    if re.search(r"\b(you can apply|you cannot apply|you are eligible|will tender)\b", body, re.I):
        sys.exit("eligibility or certainty wording")
    if re.search(r"NOT FOUND|\[open", body):
        sys.exit("working note on page")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(out, encoding="utf-8")
    print("funding page: %d cards (calls %d, authorities %d), nearest %s, signup box %s" % (len(rows), len(s1), len(s2), nearest and nearest["id"], ("preview, unconnected" if preview else "LIVE") if box else "hidden"))


if __name__ == "__main__":
    main()
