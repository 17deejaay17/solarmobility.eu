#!/usr/bin/env python3
"""Build index.html (home) for the clarity build (CTO-222, CCO-122, copy list CCO-R247 A to D, I).

Usage: python3 tools/build_home.py
The news block between <!--home-news--> and <!--/home-news--> is read from the current index.html and kept byte
identical (tools/build_news.py replaces it). Everything else is written from the strings below.
Python 3 standard library only.
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import clarity as C  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "index.html"
e = C.e

HERO_SUB = ("Solar mobility means solar cells built into or mounted on the roofs and bodies of cars, vans, buses, trucks and trailers. "
            "We map the companies, tenders, funding calls and jobs around it.")  # CCO-R247 A, approved [Denis, 13.12.2026: "1 yes"]
PROOF = "Free to use. Every entry links to its public source."  # CCO-R247 A
LINE_C = ("We sell no panels and take no supplier commissions. We also advise suppliers; "
          "we name any client involved before a review.")  # CCO-R247 C, body size, normal contrast, same section as the cards
HERO_W = (800, 1066)
CARD_SIZES = "(max-width:640px) 100vw, (max-width:900px) 50vw, 540px"

# (figure base, alt after 'Illustration:', h3, line, button label, href, small line or None)
CARDS = [
    ("card-fleet", "lorries and trailers at a logistics centre seen from above at dusk with a stylised gold solar module grid on their roofs",
     "Fleet operators and public transport",
     "Testing solar on a few vehicles? Agree the baseline, the measures and the rollout rule before the first install, so the trial gives you a clear answer.",
     "Plan a pilot with us", C.MAIL + "?subject=Solar%20Mobility", C.FIRST_CALL),
    ("card-oem", "sports car seen from above at night with a stylised gold solar cell grid on its bonnet, roof and boot lid",
     "OEMs and body builders",
     "Cars, light commercial vehicles, campers and special vehicles, where integrated solar adds range and autonomy.",
     "Explore the company map", "./map/index.html", None),
    ("card-suppliers", "SUV seen from above at dusk with a stylised gold solar cell grid on its bonnet and roof",
     "Solar and component suppliers",
     "Pilots that never turn into orders? Build the evidence and the decision rule your buyer's management can sign off.",
     "Talk about your next pilot", C.MAIL + "?subject=Solar%20Mobility", C.FIRST_CALL),
    ("card-cities", "city buses parked at a depot seen from above at dusk with a stylised gold solar module grid on their roofs",
     "Cities and procurement teams",
     "Writing a bus or truck tender? Put energy use into your spec and award criteria in a form you can verify and justify.",
     "Talk about your tender", C.MAIL + "?subject=Solar%20Mobility", "Criteria describe outcomes, never a product."),
]

TILES = [
    ("Company map", "<b>Companies, research institutes and associations working on solar for vehicles, on one map.</b> Filter by vehicle class and country.",
     "./map/index.html", "Open the map"),
    ("Tenders", "<b>Public vehicle tenders in Europe that ask for solar on the vehicle or score energy use, fuel, CO2 or lifecycle cost, each with a link to its source.</b>",
     "./tenders/index.html", "See tenders"),
    ("Funding", "<b>Open and upcoming public funding calls for buses, coaches, trucks, vans and vehicle research where solar on the vehicle may fit.</b> Each call's rules decide what is eligible.",
     "./funding/index.html", "See funding calls"),
    ("Jobs", "<b>Want to make solar on vehicles your profession?</b> Open roles at many of the companies on the map, linked straight to their own career pages.",
     "./jobs/index.html", "Browse jobs in solar mobility"),
]


def card(c):
    base, alt, h3, line, btn, href, small = c
    fig = C.figure("cardpic", "./assets/img/" + base, alt, 800, 450, sizes=CARD_SIZES)
    sm = '<p class="small muted cardnote">%s</p>' % e(small) if small else ""
    return '    <div class="card">%s<h3>%s</h3><p>%s</p><a class="more" href="%s">%s</a>%s</div>' % (fig, e(h3), e(line), href, e(btn), sm)


def main():
    cur = OUT.read_text(encoding="utf-8")
    m = re.search(r"<!--home-news-->.*?<!--/home-news-->", cur, re.S)
    if not m:
        sys.exit("news block markers not found in index.html")
    news = m.group(0)
    head = cur[:cur.index("</head>")]
    head = head.replace("<link rel=\"stylesheet\" href=\"./assets/site.css\">",
                        '<link rel="preload" as="image" type="image/webp" href="./assets/img/hero-trailers-1066.webp" '
                        'imagesrcset="./assets/img/hero-trailers-800.webp 800w, ./assets/img/hero-trailers-1066.webp 1066w" imagesizes="(max-width:900px) 100vw, 460px" fetchpriority="high">\n'
                        '<link rel="stylesheet" href="./assets/site.css">') if "rel=\"preload\"" not in head else head
    hero_fig = C.figure("heropic", "./assets/img/hero-trailers",
                        "semi trailers seen from above at dusk with a stylised gold solar module grid on their roofs",
                        1066, 1332, hero=True, sizes="(max-width:900px) 100vw, 460px", widths=HERO_W)
    tiles = "\n".join('  <div class="hcard soft">\n    <p class="eyebrow">%s</p>\n    <div class="fig"><p>%s</p><a class="btn sm" href="%s">%s</a></div>\n  </div>' % (t, b, h, l)
                      for t, b, h, l in TILES)
    news = news.replace('<div class="hero-cards"><!--home-news-->', "<!--home-news-->")
    page = head + """</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
  <a class="brand" href="./index.html"><img src="./assets/logo-dark.svg" alt="Solar Mobility, home" width="104" height="73"></a>
  <nav aria-label="Main"><a href="./map/index.html">Company map</a><a href="./tenders/index.html">Tenders</a><a href="./funding/index.html">Funding</a><a href="./jobs/index.html">Jobs</a></nav>
</div></header>
<main id="main">
<section class="hero"><div class="wrap grid">
  <div>
    <p class="eyebrow">The home for everything around Solar Mobility</p>
    <h1>Automotive and solar merged into one future: <span class="h1b">vehicles that make their own energy</span></h1>
    <p class="lead">%(sub)s</p>
    <p class="proofline">%(proof)s</p>
  </div>
  %(hero)s
</div></section>

<section style="padding-top:8px;padding-bottom:0"><div class="wrap home2">
  %(news)s
  <div class="cards hrow">
%(tiles)s
  </div>
</div></section>

<section style="padding-top:40px;padding-bottom:56px"><div class="wrap">
  <h2>Who this is for</h2>
  <div class="card long"><h2>Anyone on the solar on vehicles journey</h2><p>Curious, planning a pilot, comparing suppliers, building products or looking for your next role: the company map, the tenders, the funding calls and the jobs are here for you.</p></div>
  <div class="cards who2">
%(cards)s
  </div>
  <p class="linec">%(c)s</p>
</div></section>

<section class="about" style="padding-top:56px"><div class="wrap about-grid">
  <img class="portrait" src="./assets/denis-azhar.jpg" alt="Portrait of Denis Azhar, solar mobility advisor, smiling in a white shirt" width="240" height="280" loading="lazy">
  <div class="about-text">
  <h2>About</h2>
  <p>Solar Mobility is led by Denis Azhar.</p>
  <ul>
    <li>Nearly eight years in the automotive industry, taking vehicle integrated solar from development to industrial projects with OEMs and fleets</li>
    <li>Speaks the language of automotive development and purchasing: requirements, supplier selection, validation, start of production</li>
    <li>Restructuring and technology IP experience: reads a business case for what holds up when money is tight</li>
    <li>Personal network of solar mobility and PV experts across OEMs, PV and component suppliers, research and fleets in Europe</li>
  </ul>
  <p><a href="https://www.linkedin.com/in/denis-azhar/" rel="noopener" target="_blank">Denis on LinkedIn</a></p>
  </div>
</div></section>

<section class="contact" id="contact"><div class="wrap">
  <h2>Talk about your fleet, tender or pilot</h2>
  <p>Tell us about your vehicles, your tender or your product. 30 minute first call, no obligation.</p>
  <div class="cbox"><a class="btn" href="mailto:info@dja-advisory.com?subject=Solar%%20Mobility">Email us</a><span class="addr">info@dja-advisory.com</span></div>
</div></section>
</main>
<footer><div class="wrap">
  <p><a href="./impressum/index.html">Impressum</a> · <a href="./datenschutz/index.html">Datenschutz</a> · <a href="./map/index.html">Company map</a> · <a href="./tenders/index.html">Tenders</a> · <a href="./funding/index.html">Funding</a> · <a href="./jobs/index.html">Jobs</a></p>
</div></footer>
<script src="./assets/news.js"></script>
</body>
</html>
""" % {"sub": e(HERO_SUB), "proof": e(PROOF), "hero": hero_fig, "news": news, "tiles": tiles,
       "cards": "\n".join(card(c) for c in CARDS), "c": e(LINE_C)}
    OUT.write_text(page, encoding="utf-8")
    print("home written: %d bytes" % len(page))


if __name__ == "__main__":
    main()
