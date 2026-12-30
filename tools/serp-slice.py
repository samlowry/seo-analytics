#!/usr/bin/env python3
"""Срез выдачи Google → файлы для панели и черновик на страйк.
  python3 tools/serp-slice.py <папка среза>
Берёт evidence-plans.jsonl, evidence/results.jsonl, judge/final.jsonl, serp.jsonl и review-keys.csv
(key,verdict,reason: hold — ролик не доказывает кросс; domain или url — сменить уровень сноса).
Пишет takedown-send.csv, serp-hits.csv, strike-draft.csv, strike-draft.txt. resend.csv (target) — поданные раньше, но живые."""
import collections, csv, json, sys
from pathlib import Path
from urllib.parse import quote, urlsplit
D = Path(sys.argv[1]); DATE = D.name[:10]
jl = lambda f: [json.loads(l) for l in open(f)]
rd = lambda f: list(csv.DictReader(open(f))) if f.exists() else []
def save(f, rows, cols):
    with open(D / f, "w", newline="") as fh: w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)
h = lambda u: (urlsplit(u).hostname or "").lower().removeprefix("www.")
res = {r["key"]: r for r in jl(D / "evidence/results.jsonl")}
final = {x["host"]: x for x in jl(D / "judge/final.jsonl")}
review = {r["key"]: r for r in rd(D / "review-keys.csv")}
# Откуда узнали о сайте: сам в выдаче или по ссылке со страницы из выдачи. Страна съёмки (план) — отдельно: она бывает другой.
hits = [o for o in jl(D / "serp.jsonl") if o.get("url")]
nu = lambda u: u.split("://", 1)[-1].removeprefix("www.").rstrip("/").lower()
by = collections.defaultdict(list); found = {}
for o in hits:
    for k in {nu(o["url"]), h(o["url"])}: by[k].append(o)
for f in sorted(D.glob("[A-Z][A-Z]/chain/nodes*.jsonl")):
    for n in jl(f):
        for x in [n.get("host") or "", *n.get("hops", [])]: found.setdefault(x.removeprefix("www."), n["start"])
def source(p):
    """→ страна выдачи, пояснение, страница-источник (если сайта самого в выдаче нет)."""
    own = by.get(nu(p["start"])) or by.get(h(p["start"])) or by.get(p["domain"].removeprefix("www."))
    src = "" if own else found.get(p["domain"].removeprefix("www."), "")
    b = min(own or by.get(nu(src)) or by[h(src)], key=lambda o: (o["cc"] != p["geo"], int(o["pos"])))
    t = f"из выдачи Google {b['cc']}: {b['url']}" if own else f"по ссылке со страницы {src} из выдачи Google {b['cc']}"
    return b["cc"], t + f"; ролик снят из {p['geo']}", src
listed = {r["host"].removeprefix("www.") for r in rd(D / "candidates.csv") if r["in_corsearch"] == "1"}
cors = Path(D / "../2026-09-28/all.csv")
if cors.exists(): listed |= {r["domain_name"].lower() for r in rd(cors)}
linked = []
send, strike, held = [], [], []
for p in jl(D / "evidence-plans.jsonl"):
    r, v = res.get(p["key"]), review.get(p["key"], {})
    if not r or not r["accepted"]: continue
    if v.get("verdict") == "hold": held.append(p["key"]); continue
    level = v.get("verdict") or p["level"]; x = final.get(p["key"].split("__")[0], {})
    brand = (r.get("landing") or {}).get("brand") or ""; url = p["start"] if level == "url" else ""
    serp_cc, why, src = source(p)
    if src: linked.append((p["key"] if url else p["domain"], src))
    send.append(dict(domain=p["key"] if url else p["domain"], url=url, key=p["key"], kind="url" if url else "site", geo=serp_cc, category=p["category"], check=True,
                     checker_confidence="", checker_note=x.get("reason", ""), violation="", class_confidence="",
                     reason=why, brand_at_end=brand, final_url=r["final_url"], not_in_corsearch=p["domain"].removeprefix("www.") not in listed, sent_to_corsearch=""))
    strike.append(dict(target=url or p["domain"], level=level, domain=p["domain"], geo=serp_cc, filmed_from=p["geo"], category=p["category"], brand_at_end=brand,
                       final_url=r["final_url"], video=r["files"].get("mp4", ""), start=p["start"], note=x.get("reason", "")))
doms = {s["target"] for s in strike if s["level"] == "domain"}
under = lambda d, own: any(d != x and d.endswith("." + x) or own and d == x for x in doms)  # поддомен и страница уходят вместе с поданным доменом
strike = [s for s in {s["target"]: s for s in strike}.values() if not under(s["domain"], s["level"] == "url")]
strike.sort(key=lambda s: (s["level"], s["target"]))
save("takedown-send.csv", send, list(send[0])); save("strike-draft.csv", strike, list(strike[0]))
best = {}
for o in hits:
    k = (o["cc"], o["query"], o["url"])
    if k not in best or o["pos"] < best[k]["pos"]: best[k] = o
row = lambda o, key: dict(key=key, url=o["url"], engine="Google", geo=o["cc"], query=o["query"], position=o["pos"], date=DATE, source="our")
extra = [row(o, key) for key, src in linked for o in best.values() if nu(o["url"]) == nu(src)]  # сайт найден по ссылке: показать выдачу страницы-источника
save("serp-hits.csv", [row(o, "") for o in best.values()] + extra, ["key", "url", "engine", "geo", "query", "position", "date", "source"])
dom, url, again = [s["target"] for s in strike if s["level"] == "domain"], [quote(s["target"], safe=":/?&=%#") for s in strike if s["level"] == "url"], [r["target"] for r in rd(D / "resend.csv")]
t = ["Subject: Mostbet - takedown request", "", "Hello,", "", "Please action the following for trademark infringement (unauthorised use of the Mostbet trademark).", ""]
for n, (title, L) in enumerate([(a, b) for a, b in (("Domains - take down the whole site", dom), ("Pages - take down only these pages", url),
                                                 ("Previously submitted and still live - please action again", again)) if b], 1): t += [f"{n}. {title}", "", *(["These pages are hosted on third-party sites; please remove the page only, not the host domain.", ""] if L is url else []), *L, ""]
(D / "strike-draft.txt").write_text("\n".join(t + ["Thank you.", ""]))
print(f"в панель {len(send)}, доменов {len(dom)}, адресов {len(url)}, повторно {len(again)}, отложено {held}", dict(collections.Counter(s["geo"] for s in strike)))
