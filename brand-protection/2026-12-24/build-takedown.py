#!/usr/bin/env python3
"""Lists of this slice, from the accepted evidence videos (evidence/results.jsonl), the plans and the gate (gate.tsv).

takedown-send.csv — new targets, the columns the evidence panel reads (tools/evidence-panel/build_index.py):
  domain — the site, or for a page (kind=url) the page's key in results.jsonl; url — the page's address;
  kind — site: take the domain down, url: take only that page down (Behance, a hacked site).
resend.csv — sent before and still live; their rows and videos stay in the earlier slices of the panel.
  python3 brand-protection/2026-12-24/build-takedown.py"""
import csv, json
from pathlib import Path
from urllib.parse import urlsplit

D = Path(__file__).parent
gate = {r["target"]: r for r in csv.DictReader(open(D / "gate.tsv"), delimiter="\t")}
res = [json.loads(l) for l in open(D / "evidence/results.jsonl") if l.strip()]
plans = {json.loads(l)["key"]: json.loads(l) for l in open(D / "evidence-plans.jsonl")}
host = lambda u: (urlsplit(u).hostname or "").removeprefix("www.")
PLACE = {"behance.net": "Страница Behance", "covidbrno.cz": "Страница товара на взломанном сайте covidbrno.cz"}

rows = []
for r in res:
    if str(r.get("accepted")) != "True":
        continue
    p = plans.get(r["key"], {})
    ug = gate.get(r.get("url") or "")
    kind = "url" if r.get("category") == "url_page" or (ug and ug["kind"] == "url") else "site"
    g = (ug if kind == "url" else gate.get(r["domain"])) or {}
    brand = ((r.get("landing") or {}).get("brand") or "").replace("Casino Casino", "Casino")
    end = host(r.get("final_url") or "")
    if kind == "url":
        first = host(p.get("target") or "") if p.get("then") else ""
        mid = g.get("source", "").split("→")[-1].strip() or first
        note = (f"{PLACE.get(r['domain'], 'Страница')} под именем Mostbet. Кнопка ведёт"
                + (f" через {mid}" if mid and mid != r["domain"] else "") + f" на казино {brand} ({end}).")
        reason = f"страница под именем Mostbet ведёт на {brand}"
    else:
        note = f"Сайт под именем Mostbet. Кнопки ведут на казино {brand} ({end})."
        reason = f"Mostbet в домене или тексте; кнопки ведут на {brand}"
    if r["domain"] == "amigosdomindelo.pt":
        note = ("Обзор Mostbet, Solverde.pt, 888 и Estoril, но все кнопки, в том числе в разделе про Mostbet («Jogue agora»), "
                f"ведут через onlinecasinoportugal.vip/play на казино {brand} ({end}), которого в обзоре нет.")
        reason = f"подмена: кнопка в разделе Mostbet ведёт на {brand}"
    note += f" Записано из {g.get('geo', '')}."
    rows.append({"domain": r["key"] if kind == "url" else r["domain"], "url": r.get("url") if kind == "url" else "",
                 "kind": kind, "geo": g.get("geo", ""), "category": r.get("category"), "check": "True",
                 "checker_confidence": "", "checker_note": note, "violation": "", "class_confidence": "",
                 "reason": reason, "brand_at_end": brand, "final_url": r.get("final_url", ""),
                 "not_in_corsearch": str(g.get("in_corsearch") != "True"), "sent_to_corsearch": ""})
rows.sort(key=lambda x: (x["kind"], x["url"] or x["domain"]))
with open(D / "takedown-send.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

RESEND = [("mostbet.de.com", "strike 2026-09-28", "Behance 221424805 → mostbet.de.com → log.mostbett.de → Boomerang"),
          ("mostbetdeutschland.de", "strike 2026-09-28", "кнопки через log.mostbett.de → Boomerang (скан из AR 24.12)"),
          ("mostbet.fyi", "strike 2026-09-28", "Behance 214937219 → mostbet.fyi → Fairplay; кнопки сайта → Allpanel, Fairplay, Indibet"),
          ("mostbet-czechia.cz", "sent 2026-11-23", "с чешского IP кнопки ведут на Kingmaker (скан из CZ 24.12)"),
          ("mostbett.de", "strike 2026-09-28", "трекер log.mostbett.de: через него кнопки mostbet.de.com и mostbetdeutschland.de "
           "и Behance 221424805 ведут на Boomerang (видео 24.12)")]
with open(D / "resend.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["domain", "geo", "sent_before", "still_live_24_12"])
    for d, s, why in RESEND:
        w.writerow([d, gate.get(d, {}).get("geo", ""), s, why])
print(len(rows), "new:", sum(x["kind"] == "site" for x in rows), "sites,", sum(x["kind"] == "url" for x in rows),
      "pages;", len(RESEND), "resend")
