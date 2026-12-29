#!/usr/bin/env python3
"""Готовит повтор: строки уходят из chain/{clusters,nodes}.jsonl в *-retry-src.jsonl, и serp-chain-run.py проходит эти
адреса заново.  python3 tools/serp-chain-retry.py <папка> [--only KZ,IN] [--skip KZ]
Повторяются: error и blocked; прочитанные старой версией (без сохранённой страницы) dead_end и cross; none, где в адресе
есть Mostbet, — там прячутся прямые редиректы на чужое казино и заглушка Cloudflare на местном языке."""
import argparse, json, re, shutil
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--only", default=""); ap.add_argument("--skip", default="")
a = ap.parse_args(); only, skip = (set(filter(None, x.split(","))) for x in (a.only, a.skip))
total = 0
for f in sorted(Path(a.dir).glob("[A-Z][A-Z]/chain/clusters.jsonl")):
    cc = f.parent.parent.name
    if cc in skip or only and cc not in only: continue
    rows = [json.loads(l) for l in open(f)]
    new = {n["start"] for n in map(json.loads, open(f.parent / "nodes.jsonl")) if n.get("page")}
    again = {r["start"] for r in rows if r["verdict"] in ("error", "blocked") or r["start"] not in new and (
        r["verdict"] in ("dead_end", "cross") or r["verdict"] == "none" and re.search(r"most-?bet", r["start"], re.I))}
    if (f.parent / "clusters.json").exists() and not (f.parent / "clusters-first.json").exists():
        shutil.copy(f.parent / "clusters.json", f.parent / "clusters-first.json")
    for name in ("clusters.jsonl", "nodes.jsonl"):
        p = f.parent / name
        ls = [(json.loads(l)["start"] in again, l) for l in open(p)]
        with open(p.with_name(p.stem + "-retry-src.jsonl"), "a") as o: o.writelines(l for b, l in ls if b)
        p.write_text("".join(l for b, l in ls if not b))
    total += len(again); print(cc, len(again), end="; ")
print("всего", total)
