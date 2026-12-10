#!/usr/bin/env python3
"""Build funding/index.html from verified rows of tab Funding of the ViPV Ledger (CTO-203, CCO-121).

Usage: python3 tools/build_funding.py ROWS.json BUILD_DATE(dd.mm.yyyy) [--signup-action URL --signup-honeypot NAME]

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
    "title": "Funding for solar on vehicles and zero emission fleets in Europe",  # cleared as written; LEGAL-R87 recommends (Denis's call) H1 'Public funding for zero emission fleets and vehicle research'
    "desc": "Open public funding calls for zero emission buses, trucks and vans and for vehicle research with a solar link. Checked on official pages, updated every two weeks.",
    "eyebrow": "Funding",
    "h1": "Public funding: zero emission fleets and solar on vehicles",
    "lead": "Open and upcoming funding calls for buses, coaches, trucks and vans, and for vehicle research where solar can play a role. We search EU level and eight countries; every call listed here was checked on its official page.",  # LEGAL-R87 (3)
    "muted": "The shaded note under each call says who can use it and how.",
    "sec1": "Open calls", "sec1_intro": "Grants and research calls with an application route, sorted by deadline. Who can apply is shown on each card as published.",  # (1)
    "sec2": "Funding through public authorities", "sec2_intro": "Money that reaches buyers through regions and local authorities. The recipients are the authorities named on each card; the money can lead to bus or vehicle tenders later.",  # (2)
    "watch_h": "Coming up",
    "watch": "Announced but not yet published, so no card yet: a new Polish programme for zero emission public transport (announced by NFOŚiGW in its call schedule, planned for the turn of the year) and two Austrian Klima-Sozialfonds lines for zero emission buses and commercial vehicles (reported in the press, planned for the first half of 2027). We plan to add a card once the official call text is out.",  # (6), names who announced
    "notes1": "Information only. A selection from our fortnightly search of the sources in our method, not a complete list; we give no guarantee of completeness or accuracy. The official call text is binding; check deadlines and conditions there. Texts are our English summaries of the official pages. This page does not assess whether you or your organisation are eligible and is not advice.",  # (7) verbatim
    "notes2": "Sources: programme owners' pages and official national pages. Charging infrastructure is not covered. Last update: {build}.",
}
BADGE = {"Open": "Open", "Upcoming": "Upcoming", "Rolling": "Rolling", "Allocated": "Allocated"}

# Sign up box, LEGAL-R88 (1), (2); hidden consent version stored per contact.
CONSENT_VERSION = "f1.0-2026-12-10"
MC_CONSENT_FIELD = "CONSENTV"
CONSENT = ("Yes, send me the free Solar Mobility funding alert by email every two weeks, with short news about our own tender alerts and advisory. "
           "Sender: Denis Azhar Unternehmensberatung. You can withdraw any time via the link in every email or at info@dja-advisory.com. ")
FORMLINE = "By signing up you agree that our confirmation email tracks opens and clicks. "


def signup_box(action, honeypot):
    if not (action and honeypot):
        return ""
    act = e(action) + ("&amp;" if "?" in action else "?") + MC_CONSENT_FIELD + "=" + CONSENT_VERSION
    return ('<section class="alertbox signup" aria-labelledby="alerts-h"><div class="sintro"><p class="eyebrow">Funding alert</p>'
            '<h2 id="alerts-h">Get new calls by email</h2><p class="sshort">Free, every two weeks: new and changed calls, and the ones closing within 30 days.</p></div>'
            '<span class="sanchor" id="alerts"></span>'
            '<form class="sform" action="' + act + '" method="post" autocomplete="on">'
            '<div class="fld"><label for="mc-email">Work email</label><input type="email" id="mc-email" name="EMAIL" required autocomplete="email" placeholder="name@company.com"></div>'
            '<div class="opt"><input type="checkbox" id="mc-f" name="CONSENT" value="1" required><label for="mc-f"><span class="oc">' + CONSENT +
            '<a href="../datenschutz/index.html#funding-alert">Privacy policy</a></span></label></div>'
            '<input type="hidden" name="' + MC_CONSENT_FIELD + '" value="' + CONSENT_VERSION + '">'
            '<div class="hp" aria-hidden="true"><label>Leave this field empty <input type="text" name="' + e(honeypot) + '" tabindex="-1" value="" autocomplete="off"></label></div>'
            '<p class="oc fline">' + FORMLINE + '<a href="../datenschutz/index.html#mailchimp">Privacy policy</a></p>'
            '<div class="srow"><button class="btn" type="submit">Get the free funding alert</button>'
            '<p class="small muted">We send one confirmation email. Nothing happens until you click the link in it.</p></div></form></section>')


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


def card(r, build, gold):
    sec1 = r["section"] == 1
    b = BADGE[r["badge"]]
    if r["badge"] == "Upcoming":
        b += " (%s)" % (r.get("badge_note") or "opens " + r["opens"])
    cid = "f-" + re.sub(r"[^a-z0-9-]", "-", r["id"].lower())
    if sec1:
        period = ("Opens and deadline", "%s · %s" % (r["opens"], r["deadline"]))
        who = "Who can apply (as published)"
    else:
        period = (r["period_label"], r["period"])
        who = "Recipients (as published)"
    use = r["use"][:1].upper() + r["use"][1:]
    chk = r["checked"]
    btn = ""
    if sec1 and r["badge"] in ("Open", "Upcoming", "Rolling"):
        btn = '\n<a class="btn ghost sm" href="mailto:info@dja-advisory.com?subject=%s">Need help with a bid? Talk to us</a>' % e("Funding: " + r["name"]).replace(" ", "%20").replace("&#x27;", "%27")
    return ('<article class="tender%s" id="%s"><div class="top"><div><h3>%s</h3><p class="buyer">%s · %s</p></div><span class="badge">%s</span></div>\n'
            '<div class="facts">\n<div><p class="k">What it funds</p><p>%s</p></div>\n<div><p class="k">%s</p><p>%s</p></div>\n'
            '<div><p class="k">%s</p><p>%s</p></div>\n<div><p class="k">Budget (as published)</p><p>%s</p></div>\n'
            '<div><p class="k">Source</p><p><a href="%s" target="_blank" rel="noopener">%s</a>, checked %s</p></div>\n'
            '<div><p class="k">Contact</p><p>%s</p></div>\n</div>\n<p class="use">%s</p>%s\n</article>') % (
        " open" if gold else "", cid, e(r["name"]), e(r["owner"]), e(r["country"]), e(b),
        e(r["funds"]), who, e(r["who"]), period[0], e(period[1]), e(r["budget"]),
        e(r["source"]), e(domain(r["source"])), e(chk), contact_html(r.get("contact")), e(use), btn)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {}
    for i, a in enumerate(sys.argv):
        if a in ("--signup-action", "--signup-honeypot"):
            opt[a] = sys.argv[i + 1]
            args = [x for x in args if x != sys.argv[i + 1]]
    rows = json.load(open(args[0], encoding="utf-8"))
    build_s = args[1]
    build = datetime.datetime.strptime(build_s, "%d.%m.%Y").date()
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        sys.exit("duplicate id")
    for r in rows:  # LEGAL-R87 (a): verified, checked within 30 days, no deadline before build date
        if r.get("review") != "verified":
            sys.exit("not verified: " + r["id"])
        last = max(d(x) for x in re.findall(r"\d{2}\.\d{2}\.\d{4}", r["checked"]))
        if (build - last).days > 30 or last > build:
            sys.exit("checked date outside 30 days: " + r["id"])
        if r.get("deadline_iso") and r["deadline_iso"] < build.isoformat():
            sys.exit("deadline passed: " + r["id"])
        if r["badge"] == "Open" and r["section"] == 1 and (d(r["opens"]) or build) > build:
            sys.exit("badge Open before opening date: " + r["id"])
    s1 = sorted([r for r in rows if r["section"] == 1], key=lambda r: r["deadline_iso"] or "9999")
    s2 = [r for r in rows if r["section"] == 2]
    opens = [r for r in s1 if r["badge"] == "Open" and r["deadline_iso"]]
    nearest = min(opens, key=lambda r: r["deadline_iso"]) if opens else None
    box = signup_box(opt.get("--signup-action"), opt.get("--signup-honeypot"))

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
    parts = ['<div class="page-head"><p class="eyebrow">%s</p>\n<h1>%s</h1>\n<p class="lead">%s</p>\n<p class="muted">%s</p>\n' % (
        e(S["eyebrow"]), e(S["h1"]), e(S["lead"]), e(S["muted"]))]
    parts.append('<div class="actions">%s<a class="btn ghost" href="mailto:info@dja-advisory.com?subject=Funding">Talk to us</a></div>\n</div>\n' % (
        '<a class="btn" href="#alerts">Get the free funding alert</a> ' if box else ""))
    if nearest:
        parts.append('<div class="opennow"><span class="tagg">Closing next</span><p><b>%s</b> (%s): %s. Deadline %s. <a href="#f-%s">Go to this call</a></p></div>\n' % (
            e(nearest["name"]), e(nearest["country"]), e(nearest["oneline"]), e(nearest["deadline"]), re.sub(r"[^a-z0-9-]", "-", nearest["id"].lower())))
    parts.append('<div id="flist">')
    parts.append('<div class="tsection"><h2 class="h2s">%s <span class="muted cnt" style="font-size:18px">(%d)</span></h2><p class="muted">%s</p>' % (e(S["sec1"]), len(s1), e(S["sec1_intro"])))
    parts.append("".join(card(r, build, r is nearest) for r in s1) + "</div>\n")
    parts.append('<div class="tsection"><h2 class="h2s">%s <span class="muted cnt" style="font-size:18px">(%d)</span></h2><p class="muted">%s</p>' % (e(S["sec2"]), len(s2), e(S["sec2_intro"])))
    parts.append("".join(card(r, build, False) for r in s2) + "</div>\n")
    parts.append('<div class="tsection"><h2 class="h2s">%s</h2><p class="muted">%s</p></div>\n</div>\n' % (e(S["watch_h"]), e(S["watch"])))
    parts.append(box + "\n")
    parts.append('<div class="notes">\n<p>%s</p>\n<p>%s</p>\n<p>Know a call we missed? Write to <a class="nobr" href="mailto:info@dja-advisory.com?subject=Funding%%20tip">info@dja-advisory.com</a>.</p>\n</div>\n</div>\n' % (
        e(S["notes1"]), e(S["notes2"].format(build=build_s))))
    out = head + "".join(parts) + foot
    # asserts: no script, no external request, no mailchimp unless the box is live, counts, charging out, no eligibility verdict words
    body = out[out.index("<main"):]
    if "<script" in body:
        sys.exit("script in body")
    if re.search(r'\bsrc="https?://|url\(https?://|<link[^>]+href="https?://(?!solarmobility\.eu)', out):
        sys.exit("external request on page load")
    if not box and re.search(r"mailchimp|list-manage|signup|id=\"alerts\"", body, re.I):
        sys.exit("sign up box must be hidden")
    if body.count('class="tender') != len(rows) or body.count("<article") != len(rows):
        sys.exit("card count mismatch")
    if body.count("tender open") != (1 if nearest else 0):
        sys.exit("gold frame on exactly the Open now card")
    if re.search(r"\b(you can apply|you cannot apply|you are eligible|will tender)\b", body, re.I):
        sys.exit("eligibility or certainty wording")
    if re.search(r"NOT FOUND|\[open", body):
        sys.exit("working note on page")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(out, encoding="utf-8")
    print("funding page: %d cards (calls %d, authorities %d), nearest %s, signup box %s" % (len(rows), len(s1), len(s2), nearest and nearest["id"], "LIVE" if box else "hidden"))


if __name__ == "__main__":
    main()
