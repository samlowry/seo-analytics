#!/usr/bin/env python3
"""serp-hits.csv для панели доказательств: где сайт стоял в выдаче — поисковик, гео, запрос, позиция, страница.

Два источника:
- наша съёмка выдачи 24.12.2026 (прототип, XMLRiver: Google, десктоп, топ-10) — serp.jsonl ветки
  serp-violators-2026-12-24; PK снят дважды (snap a/b), берётся лучшая позиция пары;
- квартальный разбор отдела (таблица «Ежеквартальный анализ поисковой выдачи по GEO», получена 23.12.2026),
  листы «Площадки» и «Проверка кросса»; копия нужных столбцов — dept-serp.csv рядом.

Пишутся все строки: панель сама прикрепляет попадание к своей строке по ключу, адресу страницы или хосту,
лишние игнорирует.

  python3 build-serp-hits.py <serp.jsonl> [<xlsx отдела>]   # без xlsx берётся dept-serp.csv
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GEO = {"kazakhstan - kz": "KZ", "bd": "BD", "pakistan": "PK", "tajikistan - tj": "TJ", "russia": "RU", "argentina": "AR",
       "india": "IN", "uzbekistan - uz": "UZ", "kyrgyzstan": "KG", "malaysia - my": "MY", "morocco - ma": "MA",
       "moldova": "MD", "ghana - gh": "GH", "turkey": "TR", "azerbaijan": "AZ", "pl": "PL", "cz": "CZ"}
FIELDS = ["key", "url", "engine", "geo", "query", "position", "date", "source"]


def dept_rows(xlsx):
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, read_only=True)
    out = []
    for sheet, pos_col in (("Площадки", 4), ("Проверка кросса", 3)):
        geo = query = None
        for r in list(wb[sheet].iter_rows(values_only=True))[1:]:
            geo = r[0] or geo
            query = r[1] or query
            url = (r[2] or "").strip() if isinstance(r[2], str) else ""
            if not url or not geo or not query:
                continue
            if "google." in url.split("/")[2 if "://" in url else 0] and "/goto" in url:
                continue  # ссылка-переход Google с токеном сессии: адреса сайта в ней не видно, токен не храним
            pos = r[pos_col]
            pos = str(int(pos)) if isinstance(pos, (int, float)) else str(pos or "").strip()
            out.append({"geo": GEO.get(str(geo).strip().lower(), str(geo).strip()), "query": str(query).strip(),
                        "url": url if url.startswith("http") else "https://" + url, "position": pos, "sheet": sheet})
    return out


def main():
    serp = Path(sys.argv[1])
    best = {}
    for line in open(serp):
        o = json.loads(line)
        k = (o["cc"], o["query"], o["url"])
        if k not in best or o["pos"] < best[k]["pos"]:
            best[k] = o
    rows = [{"key": "", "url": o["url"], "engine": "Google", "geo": o["cc"], "query": o["query"],
             "position": str(o["pos"]), "date": "2026-12-24", "source": "our"} for o in best.values()]
    dcsv = HERE / "dept-serp.csv"
    if len(sys.argv) > 2:
        d = dept_rows(sys.argv[2])
        with open(dcsv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["geo", "query", "url", "position", "sheet"])
            w.writeheader()
            w.writerows(d)
    d = list(csv.DictReader(open(dcsv)))
    rows += [{"key": "", "url": x["url"], "engine": "Google", "geo": x["geo"], "query": x["query"],
              "position": x["position"] if x["position"].isdigit() else "", "date": "2026-12-23", "source": "dept"} for x in d]
    with open(HERE / "serp-hits.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"serp-hits.csv: {len(rows)} строк (наша съёмка {len(best)}, отдел {len(d)})")


if __name__ == "__main__":
    main()
