#!/usr/bin/env python3
"""Open external links in a new tab.

Every <a> whose href is http(s) on another host than solarmobility.eu gets
target="_blank" and a rel that contains noopener. Internal links, anchors and
mailto links stay as they are. Idempotent: run it after every build step.

Usage: python3 tools/external_links.py [--check]
--check changes nothing and exits 1 if an external link lacks target or noopener.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OWN_HOSTS = {"solarmobility.eu", "www.solarmobility.eu"}
A_TAG = re.compile(r"<a\s[^>]*>", re.I)
HREF = re.compile(r'\shref="(https?://([^/"?#]+)[^"]*)"', re.I)
TARGET = re.compile(r'\starget="[^"]*"', re.I)
REL = re.compile(r'\srel="([^"]*)"', re.I)


def fix_tag(tag):
    m = HREF.search(tag)
    if not m or m.group(2).lower() in OWN_HOSTS:
        return tag
    end = "/>" if tag.endswith("/>") else ">"
    body = tag[: -len(end)]
    if TARGET.search(body):
        body = TARGET.sub(' target="_blank"', body)
    else:
        body += ' target="_blank"'
    r = REL.search(body)
    if r:
        vals = r.group(1).split()
        if "noopener" not in vals:
            vals.append("noopener")
            body = body[: r.start()] + ' rel="%s"' % " ".join(vals) + body[r.end():]
    else:
        body += ' rel="noopener"'
    return body + end


def bad_tags(html):
    out = []
    for tag in A_TAG.findall(html):
        m = HREF.search(tag)
        if not m or m.group(2).lower() in OWN_HOSTS:
            continue
        r = REL.search(tag)
        if 'target="_blank"' not in tag or not r or "noopener" not in r.group(1).split():
            out.append(tag)
    return out


def main():
    check = "--check" in sys.argv
    files = sorted(p for p in ROOT.rglob("*.html") if ".git" not in p.parts)
    changed, missing = 0, 0
    for p in files:
        html = p.read_text(encoding="utf-8")
        if check:
            bad = bad_tags(html)
            missing += len(bad)
            for t in bad:
                print("%s: %s" % (p.relative_to(ROOT), t))
            continue
        new = A_TAG.sub(lambda m: fix_tag(m.group(0)), html)
        if new != html:
            p.write_text(new, encoding="utf-8")
            changed += 1
    if check:
        print("external links without new tab: %d" % missing)
        sys.exit(1 if missing else 0)
    print("files changed: %d" % changed)


if __name__ == "__main__":
    main()
