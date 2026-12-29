#!/usr/bin/env python3
"""Пачка для судей: по строке на хост выдачи — его адреса, позиции, путь каждой ссылки и файлы страниц.
  python3 tools/serp-judge-bundle.py <папка> <out.jsonl> [--skip KZ,IN] [--only KZ,IN]
Берёт cross и dead_end. Хост, поданный раньше или стоящий в драфте пересъёмки, помечается known и судьям не идёт."""
import argparse, collections, csv, json, re
from pathlib import Path
from urllib.parse import urlsplit
ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("out"); ap.add_argument("--skip", default=""); ap.add_argument("--only", default="")
a = ap.parse_args(); D = Path(a.dir); R = Path.home() / "Developer"; only, skip = (set(filter(None, x.split(","))) for x in (a.only, a.skip))
T = R / "seo-analytics@takedown-2026-12-24/brand-protection"
h = lambda u: (urlsplit(u).hostname or "").lower().removeprefix("www.")
known = {}
def add(x, why):
    x = x.strip().lower().removeprefix("www.")
    if re.fullmatch(r"[\w.-]+\.[\w-]+", x): known.setdefault(x, why)
for r in csv.DictReader(open(T / "2026-09-28/strike/strike-list.csv")): add(r["domain"], "submitted")
for r in csv.DictReader(open(T / "2026-11-20/takedown-send.csv")): add(r["domain"], "submitted")
for l in open(T / "2026-12-24/corsearch-2026-12-24.txt"): add(l.split(" (")[0], "submitted")
for r in csv.DictReader(open(R / "seo-analytics@evidence-panel/brand-protection/2026-12-16-corsearch/domains.csv")): add(next(iter(r.values())), "submitted")
for r in csv.DictReader(open(R / "seo-analytics@evidence-refilm-2026-12-28/brand-protection/2026-12-28-refilm/strike-draft.csv")):
    if r["level"] == "domain": add(r["target"], "refilm-draft")
pos = {(r["cc"], r["url"]): r for r in csv.DictReader(open(D / "candidates.csv"))}
B = collections.defaultdict(list)
for f in sorted(D.glob("[A-Z][A-Z]/chain/clusters.jsonl")):
    cc = f.parent.parent.name
    if cc in skip or only and cc not in only: continue
    N = collections.defaultdict(list)
    for n in map(json.loads, open(f.parent / "nodes.jsonl")): N[n["start"]].append(n)
    for c in map(json.loads, open(f)):
        if c["verdict"] not in ("cross", "dead_end"): continue
        p = pos.get((cc, c["start"]), {})
        B[h(c["start"])].append(dict(cc=cc, url=c["start"], script_verdict=c["verdict"], best_pos=p.get("best_pos"), queries=p.get("queries", "")[:200], serp_title=p.get("title"),
            nodes=[{k: n.get(k) for k in ("id", "parent", "edge", "link_text", "head", "url", "final", "hops", "title", "role", "mb", "others", "error")} |
                   {"landing": n["landing"]["brand"], "page_file": f"{cc}/chain/{n['page']}" if n.get("page") else None} for n in N[c["start"]]]))
(Path(a.out).parent / "known.tsv").write_text("".join(f"{k}\t{v}\n" for k, v in sorted(known.items())))
rows = [dict(host=k, known=known.get(k, ""), starts=v) for k, v in sorted(B.items())]
Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
print(len(rows), "хостов;", collections.Counter(r["known"] or "new" for r in rows), "известных доменов", len(known))
print("known:", *[r["host"] + ("*" if any(s["script_verdict"] == "cross" for s in r["starts"]) else "") for r in rows if r["known"]])
print(json.dumps([r["host"] for r in rows if not r["known"]]))
