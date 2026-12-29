#!/usr/bin/env python3
"""Снять с учёта промахи съёмки, чтобы serp-evidence-run.py снял их заново.
  python3 tools/serp-evidence-redo.py <папка> [ключ …]   # ключи — принятые, но с негодным кадром
Старый журнал копируется в evidence/results-first.jsonl. Ролики, честно дошедшие до Mostbet, не трогаются."""
import json, sys, collections
from pathlib import Path
E = Path(sys.argv[1]) / "evidence"; bad = set(sys.argv[2:]); f = E / "results.jsonl"
rows = [json.loads(l) for l in open(f)]
back = E / "results-first.jsonl"; assert not back.exists(), f"{back} уже есть"
back.write_text(f.read_text())
redo = lambda r: r["key"] in bad or not r["accepted"] and (r.get("landing") or {}).get("kind") != "mostbet"
keep = [r for r in rows if not redo(r)]
f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep))
print("оставлено", len(keep), "на пересъёмку", len(rows) - len(keep), collections.Counter(r["status"] for r in rows if redo(r)))
