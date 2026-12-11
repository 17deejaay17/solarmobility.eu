#!/usr/bin/env python3
"""Build /funding/check-inbox/, /funding/confirmed/, /funding/unsubscribed/ (CTO-203, CCO-121).

Texts word for word from doc 1UeUgPbpdjq88iFWth1sd_N1FNDdmrk3i1L3nw1Ki8AQ sections 1 to 3, cleared as written in LEGAL-R95 (1) to (3), (5), (6).
Own pages for the audience 'Solar Mobility funding alert' (CTO-F40); noindex, no sitemap entry, no script, no external request,
neutral: no sign up button, no advisory link, no Talk to us. Python 3 standard library only.
"""
import html, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
e = lambda s: html.escape(s, quote=True)
PAGES = {
    "check-inbox": dict(
        title="Confirm your email address | Solar Mobility",
        desc="One more step to confirm your sign up for the Solar Mobility funding alert.",
        h1="Please confirm your email address",
        p=["We have sent a message to the address you entered. Open it and click the confirmation button. Your sign up counts only after you have clicked.",
           "The message comes from Solar Mobility (info@dja-advisory.com). If you do not see it within a few minutes, please check your spam folder. If you entered the wrong address, you can sign up again on the funding page."]),
    "confirmed": dict(
        title="Sign up confirmed | Solar Mobility",
        desc="Your sign up for the Solar Mobility funding alert is confirmed.",
        h1="Your sign up is confirmed",
        p=["Thank you. You will now get the free Solar Mobility funding alert by email every two weeks: new and changed calls and upcoming deadlines, with short news about our own tender alerts and advisory.",
           "Every email has an unsubscribe link at the bottom. You can also withdraw at any time by writing to info@dja-advisory.com."]),
    "unsubscribed": dict(
        title="Unsubscribed | Solar Mobility",
        desc="You have been removed from the Solar Mobility funding alert.",
        h1="You are unsubscribed",
        p=["Your address has been removed from the Solar Mobility funding alert. You will get no more issues.",
           "If this was a mistake, you can sign up again on the funding page. Questions: info@dja-advisory.com."]),
}
MAIL = re.compile(r"info@dja-advisory\.com")


def para(t):
    return "<p>%s</p>" % MAIL.sub('<a class="nobr" href="mailto:info@dja-advisory.com">info@dja-advisory.com</a>', e(t))


def build(key, c):
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="robots" content="noindex">
<link rel="icon" href="../../assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../../assets/site.css">
<meta name="theme-color" content="#2B1F45">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
  <a class="brand" href="../../index.html"><img src="../../assets/logo-dark.svg" alt="Solar Mobility, home" width="104" height="73"></a>
  <nav aria-label="Main"><a href="../../map/index.html">Company map</a><a href="../../tenders/index.html">Tenders</a><a aria-current="page" href="../index.html">Funding</a><a href="../../jobs/index.html">Careers</a><a class="cta" href="mailto:info@dja-advisory.com?subject=Solar%20Mobility">Talk to us</a></nav>
</div></header>
<main id="main">
<div class="wrap"><div class="page-head" style="padding-bottom:96px;max-width:760px">
<p class="eyebrow">Funding alert</p>
<h1>{h1}</h1>
<p class="lead">{p1}</p>
<p class="muted">{p2}</p>
<p><a href="../index.html">Back to the funding page</a></p>
</div></div>
</main>
<footer><div class="wrap">
  <p><a href="../../impressum/index.html">Impressum</a> &middot; <a href="../../datenschutz/index.html">Datenschutz</a> &middot; <a href="../../map/index.html">Company map</a> &middot; <a href="../../tenders/index.html">Tenders</a> &middot; <a href="../index.html">Funding</a> &middot; <a href="../../jobs/index.html">Careers</a></p>
</div></footer>
</body>
</html>
""".format(title=e(c["title"]), desc=e(c["desc"]), h1=e(c["h1"]), p1=para(c["p"][0])[3:-4], p2=para(c["p"][1])[3:-4])


def main():
    for k, c in PAGES.items():
        out = build(k, c)
        if re.search(r"<script|https?://(?!solarmobility\.eu)", out.replace("http://www.w3.org", "")) or "Talk to us" in out.split("</header>")[1]:
            sys.exit("page %s: script, external request or Talk to us in body" % k)
        d = ROOT / "funding" / k
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(out, encoding="utf-8")
        print("funding/%s/index.html written" % k)


if __name__ == "__main__":
    main()
