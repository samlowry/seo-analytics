#!/usr/bin/env python3
"""Final verdicts of a SERP slice: <CC>/final.json (first pass, replaced by the live re-judge where there was one)
joined with the SERP data in <CC>/bundle.jsonl. Writes violators.csv (violators and unclear of every geo) and prints
the counts per geo.
  python3 tools/serp-summary.py brand-protection/2026-12-24-serp-violators KZ PK AR"""
import csv, json, sys
from collections import Counter
from pathlib import Path

S = Path(sys.argv[1])
rows, stats = [], {}
for cc in sys.argv[2:]:
    b = {json.loads(l)["host"]: json.loads(l) for l in open(S / cc / "bundle.jsonl")}
    final = json.load(open(S / cc / "final.json"))
    stats[cc] = Counter(v["verdict"] for v in final) | {"hosts": len(final)}
    for v in final:
        if v["verdict"] == "not_violator":
            continue
        x = b.get(v["host"], {})
        serp = x.get("serp", [])
        pages = v.get("pages")  # снос по адресам: позиции и запросы — только этих страниц, а не всего хоста
        if pages:
            norm = lambda u: u.rstrip("/")
            serp = [s for s in serp if norm(s.get("url", "")) in {norm(u) for u in pages}]
        best = min((s for s in serp), key=lambda s: s.get("best_pos") or 99, default={})
        queries = " | ".join(dict.fromkeys(q.strip() for s in serp for q in (s.get("queries") or "").split("|") if q.strip())) \
            if pages else best.get("queries", "")
        rows.append({"geo": cc, "verdict": v["verdict"], "host": v["host"],
                     "url": " ".join(pages) if pages else v.get("url") or best.get("url", ""),
                     "best_pos": best.get("best_pos", ""), "queries": queries,
                     "top10": any((s.get("best_pos") or 99) <= 10 for s in serp),
                     "site_type": v.get("site_type", ""), "other_brands": v.get("other_brands", ""),
                     "reason": v.get("reason", ""), "disputed_why": v.get("disputed_why", ""), "live": v.get("live", ""),
                     "in_corsearch": x.get("in_corsearch", ""), "in_takedown": x.get("in_takedown", ""),
                     "level": v.get("level", ""), "owner_decision": v.get("owner_decision", "")})
ORDER = {"violator": 0, "media": 1, "disputed": 2, "unclear": 3}  # media: not used since 25.12.2026 — a cross on a portal page is a violator with level=url
rows.sort(key=lambda r: (r["geo"], ORDER[r["verdict"]], r["best_pos"] or 99))
with open(S / "violators.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for cc, c in stats.items():
    v = [r for r in rows if r["geo"] == cc and r["verdict"] == "violator"]
    new = [r for r in v if r["in_corsearch"] != "1" and r["in_takedown"] != "1"]
    print(cc, dict(c), "| violators in top-10:", sum(r["top10"] for r in v), "| new to Corsearch:", len(new))
