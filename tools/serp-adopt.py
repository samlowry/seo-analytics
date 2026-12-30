#!/usr/bin/env python3
"""Принять глазами ролики, которые съёмщик отклонил, хотя чужой бренд в кадре виден.
  python3 tools/serp-adopt.py <папка среза>
adopt.csv: key,brand,reason. Файлы переезжают из evidence/rejected/<класс>/ в evidence/<класс>/, в results.jsonl — accepted и пометка. Повторный запуск безвреден."""
import csv, json, sys
from pathlib import Path
D = Path(sys.argv[1]); E = D / "evidence"; f = E / "results.jsonl"
A = {r["key"]: r for r in csv.DictReader(open(D / "adopt.csv"))}
rows = [json.loads(l) for l in open(f)]; n = 0
for r in rows:
    a = A.pop(r["key"], None)
    if not a or r["accepted"]: continue
    assert (r["files"].get("mp4") or "").startswith("rejected/"), r["key"]
    for ext, p in list(r["files"].items()):
        q = E / p.removeprefix("rejected/"); q.parent.mkdir(parents=True, exist_ok=True); (E / p).rename(q); r["files"][ext] = str(q.relative_to(E))
    r.update(accepted=True, adopted=a["reason"], reason=""); r["landing"] = {**(r.get("landing") or {}), "kind": "other_gambling", "brand": a["brand"]}; n += 1
f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)); print("принято глазами", n, "нет в журнале:", sorted(A))
