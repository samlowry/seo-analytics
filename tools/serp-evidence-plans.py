#!/usr/bin/env python3
"""Вердикты судей → планы съёмки: <папка>/evidence-plans.jsonl (ключ, страна, страница, ссылка) и judge/final.jsonl.
  python3 tools/serp-evidence-plans.py <папка> judge/verdicts-1.json [judge/verdicts-2.json …]
violator и probe снимаются; probe станет нарушителем, только если ролик дошёл до чужого бренда. Поданные домены пропускаются.
У нарушителя уровня url снимается каждая его страница из выдачи, где путь дошёл до кросса."""
import collections, importlib.util, json, re, sys
from pathlib import Path
from urllib.parse import urlsplit, unquote
D = Path(sys.argv[1]); MB = re.compile(r"mo[s]?s?t?-?bet|мостбет", re.I)
h = lambda u: (urlsplit(u).hostname or "").lower().removeprefix("www.")
bundle = {}
for f in sorted((D / "judge").glob("bundle-*.jsonl")):
    for r in map(json.loads, open(f)): bundle[r["host"]] = r
known = {l.split("\t")[0]: l.split("\t")[1].strip() for l in open(D / "judge/known.tsv")}
final = {}
for f in sys.argv[2:]:
    v = json.load(open(D / f)); chk = {x["host"]: x for x in v["checks"]}
    for x in v["items"] + [e | {"from_chain": True} for e in v["extra"]]:
        x = x | {k: w for k, w in chk.get(x["host"], {}).items() if w not in ("", None)} | {"first": x["verdict"]}
        old = final.get(x["host"])
        if not old or ("not_violator", "probe", "violator").index(x["verdict"]) > ("not_violator", "probe", "violator").index(old["verdict"]): final[x["host"]] = x
plans = {}
def add(key, x, start, hrefs):
    mono = bool(MB.search(h(start)) or x.get("from_chain"))
    direct = x["verdict"] == "violator" and not any(hrefs)
    tg = []
    for u in filter(None, hrefs):
        s = urlsplit(u); full = u.replace("&amp;", "&"); short = s.path if len(s.path) > 3 else s.hostname
        for t in (full, short):
            if t and t not in [y["url"] for y in tg]: tg.append({"url": t, "expect": "", "brand": x["brand"][:60]})
    plans[key] = dict(key=key, geo=x["cc"], domain=h(start), label=start, start=start, verdict=x["verdict"], level=x["level"],
        category="redirect_other" if direct else "mono_other" if mono else "url_page" if x["level"] == "url" else "mb_page_other",
        kind="redirect" if direct else "click", targets=tg[:4], cta_ok=mono or not tg,
        referer="https://www.google.com/")  # visitors come from the SERP; some pages redirect or show ads only to them
def crossed(host, url=None):
    """Links of the page the chain followed to another brand (first step from the start)."""
    out = []
    for s in bundle.get(host, {}).get("starts", []):
        if url and s["url"].rstrip("/") != url.rstrip("/"): continue
        by = {k["id"]: k for k in s["nodes"]}
        for k in s["nodes"]:
            if k["role"] != "cross": continue
            while k["parent"] not in (None, 0): k = by[k["parent"]]
            if k["parent"] == 0 and k["edge"] != "click" and k["url"] not in out: out.append(k["url"])
    return out
REDIRECT = set()  # hosts whose own page throws the visitor away with no button; none now
BY_BUTTON = {"yeewu.net", "promow.in", "it-khas.ru", "mostbetuztop.com", "mostbetmostbet.com"}  # script buttons with no address: press by the words
# the page's link opens another Mostbet-named site, whose button leads to the other brand
THEN = {"spectaris-trendforum.de": ["one-vv", "/registr"], "szabadpecs.hu": ["hustle-every-day.top"], "possible11.com": ["1xlite", "/go/"],
        "passalacte.com": ["adminclick.org"]}
GEO = {"itp-forum.ru": "RU", "xn--80aakddprjetwc0akm.xn--p1ai": "RU", "szabadpecs.hu": "RU",
       "mostbetmirror.org": "UZ", "betonmobile.ru": "RU", "gipsyteam.ru": "RU"}  # the casino opens only from there
skip = []
def finish(p, x):
    if p["domain"] in BY_BUTTON: p.update(kind="click", targets=[], cta_ok=True, category="mono_other")
    if x.get("link_text") and p["kind"] == "click": p["cta_text"] = x["link_text"].split(" (")[0].strip()[:60]
    if p["domain"] in GEO: p["geo"] = GEO[p["domain"]]
    if p["domain"] in THEN: p["then"] = THEN[p["domain"]]
for host, x in sorted(final.items()):
    if x["verdict"] == "not_violator": continue
    if known.get(host): skip.append(f"{host}({known[host]})"); continue
    add(host, x, x["url"], [] if host in REDIRECT else [x["link_href"]] + (crossed(host, x["url"]) if x["link_href"] else []))
    if x["verdict"] == "violator" and x["level"] == "url":
        n = 1
        for s in bundle.get(host, {}).get("starts", []):
            if s["script_verdict"] != "cross" or s["url"].rstrip("/") == x["url"].rstrip("/") or any(p["start"] == s["url"] for p in plans.values()): continue
            by = {k["id"]: k for k in s["nodes"]}; hrefs = []
            for k in s["nodes"]:
                if k["role"] != "cross": continue
                while k["parent"] not in (None, 0): k = by[k["parent"]]
                if k["parent"] == 0 and k["edge"] != "click" and k["url"] not in hrefs: hrefs.append(k["url"])
            n += 1; add(f"{host}__{n}", x | {"cc": s["cc"]}, s["url"], hrefs)
for p in plans.values(): finish(p, final[p["key"].split("__")[0]])
(D / "judge/final.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in final.values()))
(D / "evidence-plans.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in plans.values()))
print("хостов", len(final), collections.Counter(x["verdict"] for x in final.values()), "планов", len(plans), collections.Counter(p["verdict"] for p in plans.values()),
      dict(collections.Counter(p["geo"] for p in plans.values())), "пропущены как поданные:", skip)
