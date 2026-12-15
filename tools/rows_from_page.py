"""Rebuild the funding rows file from a built funding/index.html (CTO-214). Usage: python3 tools/rows_from_page.py funding/index.html ROWS.json. The rows file stays outside the repo; a rebuild with the same build date reproduces the page byte for byte."""
import re, sys, json, html
s = open(sys.argv[1], encoding='utf-8').read()
b = s[s.index('<main'):]
u = html.unescape
near = re.search(r'<div class="opennow">.*?<b>(.*?)</b> \((.*?)\): (.*?)\. Deadline (.*?)\. <a href="#f-(.*?)">', b, re.S)
rows = []
for sec, part in ((1, b.split('<div class="tsection">')[1]), (2, b.split('<div class="tsection">')[2])):
    for a in re.findall(r'<article.*?</article>', part, re.S):
        r = {"section": sec, "review": "verified"}
        cid = re.search(r'id="f-(.*?)"', a).group(1)
        r["id"] = cid.upper()
        r["name"] = u(re.search(r'<h3>(.*?)</h3>', a).group(1))
        ow, co = re.search(r'<p class="buyer">(.*?)</p>', a).group(1).rsplit(' · ', 1)
        r["owner"], r["country"] = u(ow), u(co)
        bc, bt = re.search(r'<span class="badge b-(\w+)">(.*?)</span>', a).groups()
        r["badge"] = bc.capitalize()
        facts = dict(re.findall(r'<div><p class="k">(.*?)</p><p>(.*?)</p></div>', a, re.S))
        r["funds"] = u(facts["What it funds"])
        r["who"] = u(facts.get("Who can apply (as published)") or facts.get("Recipients (as published)"))
        r["budget"] = u(facts["Budget (as published)"])
        src = facts["Source"]
        r["source"] = u(re.search(r'href="(.*?)"', src).group(1))
        r["checked"] = u(re.search(r', checked (.*)$', src).group(1))
        c = facts["Contact"]
        if c == "Via the call page":
            r["contact"] = ""
        else:
            m = re.match(r'<a href="mailto:(.*?)">.*?</a>(.*)$', c)
            r["contact"] = (u(m.group(1)) + u(m.group(2))) if m else u(c)
        if sec == 1:
            op, dl = facts["Opens and deadline"].split(' · ', 1)
            r["opens"] = u(op); r["deadline"] = u(re.sub(r'</?b>', '', dl))
            m = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', r["deadline"])
            r["deadline_iso"] = "%s-%s-%s" % (m.group(3), m.group(2), m.group(1)) if m else ""
            if r["badge"] == "Upcoming":
                note = re.match(r'Upcoming \((.*)\)$', u(bt)).group(1)
                if note != "opens " + r["opens"]:
                    r["badge_note"] = note
        else:
            k = [x for x in facts if x not in ("What it funds", "Recipients (as published)", "Budget (as published)", "Source", "Contact")][0]
            r["period_label"] = u(k); r["period"] = u(facts[k]); r["deadline_iso"] = ""
        r["use"] = u(re.search(r'<p class="use">(.*?)</p>', a, re.S).group(1))
        if near and near.group(5) == cid:
            r["oneline"] = u(near.group(3))
        rows.append(r)
json.dump(rows, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(rows), "rows")
