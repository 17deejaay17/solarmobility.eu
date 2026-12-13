#!/usr/bin/env python3
"""Apply the clarity build (CTO-222, CCO-R247) to pages whose generator input is not in the repo (CTO-R140 step 2).

build_tenders.py and build_funding.py need ROWS.json, kept outside the repo, and cannot be re-run on a branch without it.
Both scripts now write the same blocks themselves (tools/clarity.py), so their next live build gives the identical result.
This script splices the same strings into the pages as they stand today, so the branch preview shows the finished pages:
  1. menu and footer label Careers -> Jobs on every html page (the jobs page comes from build_jobs.py);
  2. map: help band at the page end (E);
  3. tenders: 'Talk to us' button in the page head removed, 'Where we help' block at the page end (F);
  4. funding: the 7 card help lines and buttons removed, one page level block at the page end (G).
Idempotent. Usage: python3 tools/apply_clarity_pages.py
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import clarity as C  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


def rw(path, fn):
    s = path.read_text(encoding="utf-8")
    t = fn(s)
    if t != s:
        path.write_text(t, encoding="utf-8")
        return True
    return False


def rename(s):
    return s.replace(C.NAV_OLD, C.NAV_NEW)


def map_page(s):
    if "helpband" in s:
        return s
    return s.replace("</main>", C.MAP_BLOCK + "</main>", 1)


def tenders_page(s):
    s = s.replace('<div class="actions"><a class="btn ghost" href="mailto:info@dja-advisory.com?subject=Solar%20Mobility">Talk to us</a></div>\n', "", 1)
    if 'class="helpcard"' in s:
        return s
    marker = "<script>\n(function(){"
    assert s.count(marker) == 1
    return s.replace(marker, C.TENDERS_BLOCK + marker, 1)


def funding_page(s):
    s = re.sub(r'\n<a class="btn ghost sm" href="mailto:info@dja-advisory\.com\?subject=Funding:[^"]*">Need help with an application\? Talk to us</a>', "", s)
    if "helpband" in s:
        return s
    return s.replace("</main>", C.FUNDING_BLOCK + "</main>", 1)


def main():
    changed = []
    for f in sorted(list(ROOT.glob("*.html")) + list(ROOT.glob("*/index.html")) + list(ROOT.glob("*/*/index.html"))):
        if rw(f, rename):
            changed.append(str(f.relative_to(ROOT)))
    for rel, fn in (("map/index.html", map_page), ("tenders/index.html", tenders_page), ("funding/index.html", funding_page)):
        if rw(ROOT / rel, fn):
            changed.append(rel)
    print("changed:", ", ".join(sorted(set(changed))) or "none")


if __name__ == "__main__":
    main()
