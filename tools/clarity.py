"""Shared copy and blocks of the clarity build (CTO-222, CCO-122, copy list CCO-R247).

Every text below is word for word from CCO-R247 (cleared in LEGAL-R104 and LEGAL-R105, 13.12.2026).
Python 3 standard library only. Imported by build_home.py, build_tenders.py, build_funding.py and apply_clarity_pages.py.
"""
import html

e = lambda s: html.escape(s, quote=True)

MAIL = "mailto:info@dja-advisory.com"
FIRST_CALL = "30 minute first call, no obligation."

# Picture caption (LEGAL-R105, CCO-R247 I). ONE constant: if Denis or Legal rule that the Gemini area mask counts as AI use,
# swap both lines to 'Illustration: solar cells added with AI' and 'Illustration, edited with AI:' and rebuild (LEGAL-N109).
LABEL = "Illustration: solar cells added digitally"
ALT_PREFIX = "Illustration:"


def figure(cls, src_base, alt, w, h, hero=False, sizes="100vw", widths=(800, 1600)):
    """<figure> with the picture and its own figcaption directly under it (no overlay, no badge)."""
    srcset = ", ".join("%s-%d.webp %dw" % (src_base, wd, wd) for wd in widths)
    lazy = ' fetchpriority="high"' if hero else ' loading="lazy" decoding="async"'
    return ('<figure class="%s"><img src="%s-%d.webp" srcset="%s" sizes="%s" alt="%s %s" width="%d" height="%d"%s>'
            '<figcaption class="illu">%s</figcaption></figure>') % (
        cls, src_base, widths[0], srcset, sizes, ALT_PREFIX, e(alt), w, h, lazy, e(LABEL))


def contact_block(h2, line, button, subject, small=None, section_style=' style="margin-top:56px"'):
    """Page end help band in the .contact style (map, funding). small = line under the button (None: no line)."""
    addr = '<span class="addr">%s</span>' % e(small) if small else ""
    return ('<section class="contact helpband"%s><div class="wrap">\n  <h2>%s</h2>\n  <p>%s</p>\n'
            '  <div class="cbox"><a class="btn" href="%s?subject=%s">%s</a>%s</div>\n</div></section>\n') % (
        section_style, e(h2), e(line), MAIL, subject, e(button), addr)


MAP_BLOCK = contact_block(
    "Shortlisted a few suppliers?",
    "Before you ask for offers, pin down what a pilot must prove: roof data, energy need, installer, warranty, measurement.",
    "Talk about your pilot", "Solar%20Mobility%20pilot", FIRST_CALL)

FUNDING_BLOCK = contact_block(
    "Applying for one of these calls?",
    "We help you plan and write the application, paid by time spent, never by success. Whether you qualify is decided by the programme.",
    "Talk about an application", "Funding%20application", None)

TENDERS_BLOCK = (
    '<section class="helpcard" style="padding-top:56px;padding-bottom:64px"><div class="wrap">\n  <h2>Where we help</h2>\n  <div class="cards who2">\n'
    '    <div class="card"><h3>A tender your product could fit?</h3><p>Find out which vehicle makers are likely to bid and reach them before the deadline.</p>'
    '<a class="more" href="%(m)s?subject=Solar%%20Mobility%%20tender">Talk about this tender</a><p class="small muted cardnote">Paid by time spent, never by result.</p></div>\n'
    '    <div class="card"><h3>Writing your own tender?</h3><p>See what other buyers scored on energy on this page, then write criteria you can verify.</p>'
    '<a class="more" href="%(m)s?subject=Solar%%20Mobility%%20tender">Talk about your tender</a><p class="small muted cardnote">%(f)s</p></div>\n'
    '  </div>\n</div></section>\n') % {"m": MAIL, "f": FIRST_CALL}

NAV_OLD = ">Careers</a>"
NAV_NEW = ">Jobs</a>"
