#!/usr/bin/env python3
"""Обзорник: сносить страницы или сайт. Считает страницы про Mostbet, где кнопка уводит на чужой бренд.

python3 tools/reviewer-verdict.py <папка reviewers>  → crosses.csv (страницы с кроссом), verdict.csv
Языковые версии одной страницы — одна страница. 5 и больше разных страниц — массово, сносится сайт.
"""
import csv, glob, importlib.util, json, re, sys, types
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit
MASS = 5
D = Path(sys.argv[1]); H = Path(__file__).resolve().parent
rc = types.ModuleType("rc"); exec((H / "reviewer-cross.py").read_text().replace("asyncio.run(main(sys.argv[1]))", ""), rc.__dict__)
GO = re.compile(r"/(go|goto|visit|trk|ir|links|launch|link_to\w*|claim-bonus)/|link_to_|go-default|/promo[a-z]{3,}/?$|//go\.|redir|refpa|29winbd|1win=|penaltygame|cisadminpanel|/ratings/go/|[?&](tag|btag|stag|partner|promo|referralCode)=|partnerprofitpath|gate707|lkzq", re.I)
NOT = re.compile(r"/promokody|affiliate|/promocode/|/software/|play-responsible|/news/", re.I)
# подпись «Мостбет», а ведёт на чужой бренд — подтверждено роликами: редирект → куда
FALSE_MB = {("meta-ratings.kz", "/promomostbet"): "1xBet", ("metaratings.ru", "/promomostbet"): "Winline", ("metaratings.tj", "/promomostbet"): "Parimatch",
            ("vprognoze.ru", "/go/mostbet"): "Fonbet"}
# адреса без имени бренда: чей — видно по карточкам других страниц и по роликам
CODES = {"/0CNMXrlR": "europa777", "/w/bk/1265754/": "1win/1xbet", "/w/bk/309659/": "1win/1xbet", "/tFf1Wj": "1win", "/LrHFwX": "1xbet", "/6qmZkD": "betwinner", "/4fbmjc": "melbet"}
LANG = re.compile(r"^/(?:es-mx|es|en|de|hu|ru|fr|pt|pl|hr|kk|az|uz|bn|hi|mx)(?=/)", re.I)

def foreign(h, l):
    u = l["u"]; path = urlsplit(u).path
    if NOT.search(u) or not GO.search(u): return None
    for (s, p), b in FALSE_MB.items():
        if s == h and path.startswith(p): return b
    for c, b in CODES.items():
        if c in u + "/": return b
    if rc.MB.search(unquote(u).split("?")[0]) : return None
    end = urlsplit((l.get("end") or "- ").split(" ", 1)[1]).hostname or ""
    near = f"{unquote(u)} {l['t']} {l['alt']}"
    m = rc.BR.search(near) or rc.BR.search(end) or rc.BR.search(l["ctx"])
    if m and not (rc.MB.search(near) and not rc.BR.search(near)): return m[0].lower()
    s = re.search(r"/(?:visit|go|goto|launch|trk)/(?:casino-review/)?([a-z][a-z0-9.-]{3,})", path)
    if s and s[1] not in ("bonus", "default") and not s[1].startswith("w/"): return s[1]
    if "/claim-bonus/" in path and re.search(r"\blogo\b", l["ctx"], re.I) and not rc.MB.search(l["ctx"] + l["t"]): return "казино рядом: " + l["ctx"][:40]
    return None

pages = defaultdict(dict)
for f in [D / "http.jsonl", *map(Path, sorted(glob.glob(str(D / "browser-*.jsonl")))), *map(Path, sorted(glob.glob(str(D / "r[0-9]-*.jsonl"))))]:
    for line in open(f):
        d = json.loads(line)
        if not str(d["code"]).startswith(("200", "304", "403+")) or "/go/" in d["url"] or re.search(r"/promomostbet|/comment-", d["url"]): continue
        if not rc.MB.search(unquote(d["url"]) + d["h1"] + d["title"]): continue
        fr = sorted({b for l in d["links"] if (b := foreign(d["site"], l))})
        p = pages[d["site"]].setdefault(d["url"], {"b": set(), "src": set()}); p["b"] |= set(fr); p["src"].add(f.stem)
tot = defaultdict(int)
for r in csv.DictReader(open(D / "pages.csv")): tot[r["site"]] += "/comment-" not in r["url"]
def key(h, u):
    s = urlsplit(u)
    if h == "slotscalendar.com":  # одно предложение на разных языках: по сумме и игре
        p = unquote(s.path).lower(); usd = "usd-free" in p or "con-100-usd" in p or "up-to-100" in p
        return "code" if "cod" in p or "код" in p else "100usd" if usd else "30fs" if "burning" in p else "100fs"
    return re.sub(r"code-promo|codigo-de-promocion|codigo-promocional|promokod\b|promo-code", "promo", LANG.sub("", s.path)).rstrip("/").removesuffix("-1").lower()
w1 = csv.writer(open(D / "crosses.csv", "w", newline="")); w1.writerow(["site", "url", "brands"])
w2 = csv.writer(open(D / "verdict.csv", "w", newline="")); w2.writerow(["site", "level", "mostbet_pages_found", "checked", "cross_urls", "cross_unique"])
tj = D / "metaratings-tj-buttons.txt"  # кнопка на /promomostbet (→ Parimatch, ролик) по коду страниц: туннель TJ не держится
for l in open(tj) if tj.exists() else []:
    if l.startswith("200 best") and not l.rstrip().endswith("[]"):
        pages["metaratings.tj"].setdefault("https://metaratings.tj/" + l.split()[1], {"b": set(), "src": set()})["b"].add("Parimatch")
for l in open(D / "sites.tsv"):
    h = l.split("\t")[0]; x = {u: p for u, p in pages[h].items() if p["b"]}; n = len({key(h, u) for u in x})
    for u, p in sorted(x.items()): w1.writerow([h, u, "; ".join(sorted(p["b"])[:5])])
    w2.writerow([h, "site" if n >= MASS else "page", tot[h], len(pages[h]), len(x), n])
    print(f"{'САЙТ' if n >= MASS else 'стр.'} {h:28} найдено {tot[h]:4} проверено {len(pages[h]):3} кросс {len(x):3} разных {n:3} |", "; ".join(sorted({b for p in x.values() for b in p["b"]})[:5])[:90])
