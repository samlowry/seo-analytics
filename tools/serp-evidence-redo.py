#!/usr/bin/env python3
"""Снять с учёта промахи съёмки, чтобы serp-evidence-run.py снял их заново.
  python3 tools/serp-evidence-redo.py <папка> [--only] [ключ …]   # ключи — принятые, но с негодным кадром; --only — снять с учёта лишь их
Старый журнал копируется в evidence/results-first.jsonl (второй раз — results-second.jsonl). Ролики, честно дошедшие до Mostbet, не трогаются."""
import json, sys, collections
from pathlib import Path
E = Path(sys.argv[1]) / "evidence"; only = "--only" in sys.argv; bad = set(sys.argv[2:]) - {"--only"}; f = E / "results.jsonl"
rows = [json.loads(l) for l in open(f)]
back = next((E / f"results-{n}.jsonl" for n in ("first", "second", "third", "fourth", "fifth") if not (E / f"results-{n}.jsonl").exists()), E / "results-fifth.jsonl"); assert not back.exists(), f"{back} уже есть"
back.write_text(f.read_text())
redo = lambda r: r["key"] in bad or not only and not r["accepted"] and (r.get("landing") or {}).get("kind") != "mostbet"
keep = [r for r in rows if not redo(r)]
f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep))
print("оставлено", len(keep), "на пересъёмку", len(rows) - len(keep), collections.Counter(r["status"] for r in rows if redo(r)))
