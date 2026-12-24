#!/usr/bin/env python3
"""takedown-send.csv for this slice: the accepted evidence videos (evidence/results.jsonl) joined with the gate
(gate.tsv) and the notes below. kind=site — the domain goes to Corsearch; kind=url — only that page is taken down
(a platform page: Behance, a hacked site). status: new — not sent before; resend — sent before and still live.
  python3 brand-protection/2026-12-24/build-takedown.py"""
import csv, json
from pathlib import Path

D = Path(__file__).parent
gate = {r["target"]: r for r in csv.DictReader(open(D / "gate.tsv"), delimiter="\t")}
res = [json.loads(l) for l in open(D / "evidence/results.jsonl") if l.strip()]
plans = {json.loads(l)["key"]: json.loads(l) for l in open(D / "evidence-plans.jsonl")}

# sent before and still live (strike of 28.09.2026 / sending of 23.11.2026), checked today
RESEND = {"mostbet.de.com": "strike 2026-09-28", "mostbetdeutschland.de": "strike 2026-09-28",
          "mostbet.fyi": "strike 2026-09-28", "mostbet-czechia.cz": "sent 2026-11-23"}

rows = []
for r in res:
    if str(r.get("accepted")) != "True":
        continue
    p = plans.get(r["key"], {})
    ug = gate.get(r.get("url") or "")
    kind = "url" if r.get("category") == "url_page" or (ug and ug["kind"] == "url") else "site"
    target = r.get("url") if kind == "url" else r["domain"]
    g = gate.get(target) or gate.get(r["domain"]) or {}
    land = r.get("landing") or {}
    rows.append({"target": target, "kind": kind, "geo": g.get("geo", ""), "category": r.get("category"),
                 "brand_at_end": land.get("brand", "").replace("Casino Casino", "Casino"), "final_url": r.get("final_url", ""),
                 "via": p.get("then") or "", "video": (r.get("files") or {}).get("mp4", ""),
                 "in_corsearch_base": g.get("in_corsearch", ""), "status": "resend" if target in RESEND else "new",
                 "sent_before": RESEND.get(target, "")})
for t, why in RESEND.items():
    if not any(x["target"] == t for x in rows):
        g = gate.get(t, {})
        rows.append({"target": t, "kind": "site", "geo": g.get("geo", ""), "category": g.get("scanned_class", ""),
                     "brand_at_end": "", "final_url": "", "via": "", "video": "", "in_corsearch_base": g.get("in_corsearch", ""),
                     "status": "resend", "sent_before": why})
rows.sort(key=lambda x: (x["status"], x["kind"], x["target"]))
with open(D / "takedown-send.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
print(len(rows), "rows:", {k: sum(1 for x in rows if (x["status"], x["kind"]) == k) for k in {(x["status"], x["kind"]) for x in rows}})
