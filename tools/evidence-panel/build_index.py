"""Собрать data.json для панели доказательств из каталога скана 2026-09-28.

База — brand-scan/report/takedown-send.csv (весь список на снос). К каждой строке:
видео из evidence/results.jsonl (в пакете или отказ с причиной), строка страйка из
strike/strike-list.csv, метка Corsearch из all.csv, сохранённая главная из brand-scan/html/.

Поиск должен находить домен и там, где он не первый в цепочке: mostbet-kg.kg своего
ролика не имеет, но в 120 роликах редиректоры переезжают на него. Поэтому в `via`
лежат все хосты из журналов роликов и конечный адрес.

Срезов может быть несколько: первый — основной (2026-09-28), следующие — добавленные позже
(например, 2026-11-20 — ручная проверка двух доменов). Список на снос в срезе — либо
brand-scan/report/takedown-send.csv, либо takedown-send.csv в корне; strike/ и all.csv необязательны,
метка Corsearch ищется во всех срезах.
Срез может быть и отчётом Corsearch о снятых (domains.csv с колонкой taken_down, например
2026-12-16-corsearch): его домены получают метку «снят <дата среза>», кроме тех, где запущен отзыв. В domain_name
отчёта бывает и адрес страницы: он сверяется и с ключом строки, и с её адресом. Строка помнит свой срез (`src`),
по нему сервер ищет файлы.

Колонка key в takedown-send.csv (необязательная): ключ ролика и сохранённой страницы, если он не совпадает с
доменом строки (сайт, записанный со своей страницы, — covidbrno.cz).
checked.csv в срезе (необязательный): статус каждого адреса из очереди отдела. Запись прикрепляется в queue
к строкам из targets (из любого среза); если targets пуст или ни одна строка не нашлась — своя строка kind=checked.
live-check.csv в срезе (необязательный): наша проверка, жива ли страница; последняя запись по ключу — в live_check.
serp-hits.csv в срезе (необязательный): где сайт стоял в выдаче — поисковик, гео, запрос, позиция, страница, дата,
чья съёмка (our — наша, dept — отдел). Прикрепляется в serp.

Срез пересъёмки (ролики по странам: evidence/<СТРАНА>/results.jsonl, без списка на снос): строк не добавляет.
Принятый ролик заменяет в строке прежний (video.src — срез, где лежит файл), отказ дописывается к прежнему;
review.csv (domain,verdict=hold,reason) — ролики, отбракованные при просмотре: считаются отказом;
и то и другое — в video.refilm (страна, дата, принят, причина).

Запуск: python3 build_index.py <срез> [<срез> …] <выходной data.json>
"""

import csv
import gzip
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

CLASSES = {
    "mono_other": "Монобренд → реклама только чужих",
    "mono_hidden": "Монобренд → скрытые ссылки на чужих",
    "bait": "Приманка",
    "redirect_other": "Редирект на чужую рефку",
    "mono_mixed": "Монобренд → Mostbet и чужие",
    "discredit": "Дискредитация бренда",
    "mb_page_other": "Статья про Mostbet → реклама чужих",
    "url_page": "Страница площадки → нарушитель",
    "checked": "Проверен по очереди отдела",
}

# Сохранённые главные: какой вариант брать, если нарушение не находится ни в одном.
PAGE_KINDS = ["browser", "http", "http-mobile", "http-google-mobile", "http-googlebot"]
PAGE_LABEL = {
    "browser": "Человек, браузер",
    "http": "Исходник, компьютер",
    "http-mobile": "Исходник, телефон",
    "http-google-mobile": "Google, телефон",
    "http-googlebot": "Google, компьютер",
}

URL_RE = re.compile(r"https?://([A-Za-z0-9.\-]+)")
HOSTS_RE = re.compile(r"hosts: ([A-Za-z0-9.\-, ]+)")
NOTE_HOST_RE = re.compile(r"\b((?:[a-z0-9\-]+\.)+[a-z]{2,})\b")
SCAN_RE = re.compile(r"\(scan: ([A-Za-z0-9.\-]+\.[a-z]{2,})\)")


def host(url: str) -> str:
    try:
        h = urlsplit(url).hostname or ""
    except ValueError:
        return ""
    return h.lower().removeprefix("www.")


def norm_url(u: str) -> str:
    """Адрес для сверки: без схемы, www. и косой черты в конце, в нижнем регистре."""
    u = (u or "").strip().lower()
    u = re.sub(r"^[a-z]+://", "", u).removeprefix("www.")
    return u.rstrip("/")


def chain_hosts(rec: dict) -> tuple[list[str], list[str]]:
    """Все хосты из журналов ролика; отдельно — «улики» (скрытые и чужие ссылки)."""
    seen, clues = [], []
    for a in rec.get("attempts", []):
        for line in a.get("log", []):
            for h in URL_RE.findall(line):
                h = h.lower().removeprefix("www.")
                if h not in seen:
                    seen.append(h)
            for m in HOSTS_RE.findall(line):
                for h in m.split(","):
                    h = h.strip().lower()
                    if h and h not in clues:
                        clues.append(h)
            for h in SCAN_RE.findall(line):
                if h.lower() not in clues:
                    clues.append(h.lower())
    return seen, clues


def pick_page(html_dir: Path, domain: str, needles: list[str]) -> dict | None:
    """Вариант сохранённой главной: первый, где встречается улика, иначе первый по порядку."""
    found = [k for k in PAGE_KINDS if (html_dir / f"{domain}.{k}.html.gz").exists()]
    if not found:
        return None
    needles = [n for n in needles if n and n != domain]
    chosen, hit = found[0], ""
    for k in found:
        try:
            text = gzip.open(html_dir / f"{domain}.{k}.html.gz", "rt", errors="replace").read().lower()
        except (OSError, EOFError):
            continue
        n = next((n for n in needles if n in text), "")
        if n:
            chosen, hit = k, n
            break
    return {"kind": chosen, "label": PAGE_LABEL[chosen], "has": hit, "all": found}


def load_root(root: Path, cors: dict, added: bool) -> list[dict]:
    ev = root / "evidence"
    html_dir = root / "brand-scan" / "html"
    results = {}
    if (ev / "results.jsonl").exists():
        for line in open(ev / "results.jsonl", encoding="utf-8"):
            d = json.loads(line)
            results[d.get("key") or d["domain"]] = d
    strike = {r["domain"]: r for r in load_csv(root / "strike" / "strike-list.csv")}
    send = root / "brand-scan" / "report" / "takedown-send.csv"
    if not send.exists():
        send = root / "takedown-send.csv"

    rows = []
    for r in load_csv(send):
        dom = r["domain"]  # ключ строки: домен сайта, у страницы (kind=url) — её ключ из results.jsonl
        vkey = r.get("key") or dom  # ключ ролика и сохранённой страницы, если сайт записан со своей страницы
        rec = results.get(vkey)
        via, clues = chain_hosts(rec) if rec else ([], [])
        final_host = host(r["final_url"])
        video = None
        if rec:
            mp4 = rec["files"].get("mp4") if rec.get("files") else None
            if not rec["accepted"] and mp4 and not mp4.startswith("rejected/"):
                mp4 = "rejected/" + mp4
            files = rec.get("files") or {}
            png = files.get("png") or files.get("jpg")
            if png and not rec["accepted"] and not png.startswith("rejected/"):
                png = "rejected/" + png
            if mp4 and not (ev / mp4).exists():
                mp4 = None
            video = {
                "accepted": rec["accepted"],
                "reason": rec.get("reason", ""),
                "mp4": mp4,
                "png": png if png and (ev / png).exists() else None,
                "landing": (rec.get("landing") or {}).get("brand") or "",
                "final_url": rec.get("final_url") or "",
            }
            if rec.get("final_url"):
                via.append(host(rec["final_url"]))
        if final_host:
            via.append(final_host)
        via = [h for h in dict.fromkeys(via) if h and h != dom and h != host(r.get("url") or "")]  # у страницы её площадка — не звено цепочки
        s = strike.get(dom)
        rows.append({
            "domain": dom,
            "url": r.get("url") or "",  # страница на площадке (Behance, статья): снос по адресу, а не по домену
            "kind": r.get("kind") or "site",
            "cls": r["category"],
            "cls_name": CLASSES.get(r["category"], r["category"]),
            "note": r["checker_note"],
            "reason": r["reason"],
            "conf": r["checker_confidence"],
            "final_url": r["final_url"],
            "via": via,
            "video": video,
            "strike": {"tag": s["tag"], "label": s["label"]} if s else None,
            "corsearch": cors.get(dom),
            "src": root.name,
            "added": root.name if added else "",
            "sent": r.get("sent_to_corsearch") or "",  # дата отправки в Corsearch на снос, если отмечена
            "page": page_for(html_dir, [vkey, dom], clues + NOTE_HOST_RE.findall(r["checker_note"].lower()) + via),
            "queue": [],
            "live_check": None,
            "serp": [],
        })
    return rows


def page_for(html_dir: Path, names: list[str], needles: list[str]) -> dict | None:
    """Сохранённая страница по первому имени, под которым она есть; имя — в key, по нему сервер её отдаёт."""
    for name in dict.fromkeys(names):
        page = pick_page(html_dir, name, needles)
        if page:
            return page | {"key": name}
    return None


def checked_row(root: Path, q: dict) -> dict:
    """Своя строка для адреса из очереди отдела, которого нет в списке на снос."""
    return {
        "domain": "q:" + q["url"], "url": q["url"], "kind": "checked", "cls": "checked",
        "cls_name": CLASSES["checked"], "note": q["note"], "reason": "", "conf": "",
        "final_url": "", "via": [], "video": None, "strike": None, "corsearch": None,
        "src": root.name, "added": "", "sent": "", "page": None, "queue": [q], "live_check": None, "serp": [],
    }


def apply_refilm(root: Path, by_dom: dict) -> tuple[int, int]:
    """Ролики пересъёмки: принятый заменяет прежний ролик строки, у отказа остаётся прежний с отметкой о попытке."""
    ok = no = 0
    hold = {r["domain"]: r["reason"] for r in load_csv(root / "review.csv") if r["verdict"] == "hold"}
    for f in sorted((root / "evidence").glob("[A-Z][A-Z]/results.jsonl")):
        cc = f.parent.name
        for line in open(f, encoding="utf-8"):
            rec = json.loads(line)
            if rec["accepted"] and rec["domain"] in hold:  # отбраковано при просмотре последнего кадра
                rec |= {"accepted": False, "reason": "review: " + hold[rec["domain"]]}
            row = by_dom.get(rec["domain"])
            if not row or (row["video"] or {}).get("refilm", {}).get("accepted"):
                continue
            mark = {"geo": cc, "date": root.name[:10], "accepted": bool(rec["accepted"]), "reason": rec.get("reason", "")}
            if not rec["accepted"]:
                no += 1
                row["video"] = (row["video"] or {"accepted": False, "reason": rec.get("reason", ""), "mp4": None, "png": None,
                                                 "landing": "", "final_url": ""}) | {"refilm": mark}
                continue
            ok += 1
            files = rec.get("files") or {}
            pick = lambda k: f"{cc}/{files[k]}" if files.get(k) and (f.parent / files[k]).exists() else None
            row["video"] = {"accepted": True, "reason": "", "mp4": pick("mp4"), "png": pick("png") or pick("jpg"),
                            "landing": (rec.get("landing") or {}).get("brand") or "", "final_url": rec.get("final_url") or "",
                            "src": root.name, "refilm": mark}
            via, _ = chain_hosts(rec)
            for h in via + [host(rec.get("final_url") or "")]:
                if h and h != row["domain"] and h not in row["via"]:
                    row["via"].append(h)
    return ok, no


def attach_hit(row: dict, r: dict, n: int, rows_n: int) -> tuple[int, int]:
    """Попадание в выдаче — в row["serp"], без повторов (поисковик, гео, запрос, позиция, адрес)."""
    h = {k: (r.get(k) or "").strip() for k in ("url", "engine", "geo", "query", "position", "date", "source")}
    sig = (h["engine"], h["geo"], h["query"].lower(), h["position"], norm_url(h["url"]))
    if any((x["engine"], x["geo"], x["query"].lower(), x["position"], norm_url(x["url"])) == sig for x in row["serp"]):
        return n, rows_n
    rows_n += not row["serp"]
    row["serp"].append(h)
    return n + 1, rows_n


def load_csv(p: Path) -> list[dict]:
    return list(csv.DictReader(open(p, encoding="utf-8"))) if p.exists() else []


def main() -> None:
    roots, out = [Path(x) for x in sys.argv[1:-1]], Path(sys.argv[-1])
    cors = {}
    for root in roots:
        for r in load_csv(root / "all.csv"):
            cors[r["domain_name"]] = {
                "label": r["infringement_type"],
                "taken_down": r["taken_down"] == "True",
                "moderated": r["moderation_date"][:10],
            }
    by_dom = {}
    for n, root in enumerate(roots):
        for row in load_root(root, cors, added=n > 0):
            by_dom[row["domain"]] = row  # более поздний срез заменяет строку раннего
    for root in roots:
        if ok_no := apply_refilm(root, by_dom):
            if any(ok_no):
                print(f"пересъёмка {root.name}: принято {ok_no[0]}, отказов {ok_no[1]}")

    # Очередь отдела: checked.csv в срезе. Запись прикрепляется к строкам из targets, строки не заменяет;
    # без найденных строк становится своей строкой kind=checked с ключом «q:<адрес>».
    queued = 0
    checked = {}
    for root in roots:
        for r in load_csv(root / "checked.csv"):
            q = {k: r.get(k) or "" for k in ("url", "geo", "source", "status", "status_text", "note")}
            queued += 1
            targets = (r.get("targets") or "").split()
            hit = [t for t in targets if t in by_dom]
            for t in hit:
                by_dom[t]["queue"].append(q)
            if set(targets) - set(hit):
                print(f"очередь: нет строк {', '.join(sorted(set(targets) - set(hit)))} для {q['url']}")
            if not hit:
                checked["q:" + q["url"]] = checked_row(root, q)
    rows = list(by_dom.values()) + [x for k, x in checked.items() if k not in by_dom]
    by_url = {}
    for row in rows:
        by_url.setdefault(row["domain"], row)
        if row["url"]:
            by_url.setdefault(norm_url(row["url"]), row)

    # Наша проверка, жива ли страница: live-check.csv в срезе (key,url,date,live,note), live=True/False.
    # Ключ — ключ строки; пустой ключ — сверка по адресу. По ключу берётся запись с самой поздней датой.
    for root in roots:
        for r in load_csv(root / "live-check.csv"):
            row = by_url.get(r.get("key") or "") or by_url.get(norm_url(r.get("url") or ""))
            if not row:
                print(f"live-check: нет строки для {r.get('key') or r.get('url')}")
                continue
            # Дата — ISO (2026-12-25): сравнивается строкой; 25.12.2026 переводим, иначе «последняя» выбралась бы неверно.
            d = (r.get("date") or "").strip()
            m = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", d)
            if m:
                d = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
            lc = {"date": d, "live": r.get("live") == "True", "url": r.get("url") or "",
                  "note": r.get("note") or ""}
            if not row["live_check"] or lc["date"] >= row["live_check"]["date"]:
                row["live_check"] = lc

    # Где сайт нашёлся в выдаче: serp-hits.csv в срезе (key,url,engine,geo,query,position,date,source).
    # Строка ищется по ключу, затем по адресу страницы, затем по хосту адреса. Наши съёмки выдачи (source=our) и
    # квартальный разбор отдела (source=dept) идут одним списком, по позиции.
    # Адрес из очереди отдела (поиск Behance) ведёт к нескольким строкам-целям — попадание получают все они.
    by_queue = {}
    for row in rows:
        for e in row["queue"]:
            by_queue.setdefault(norm_url(e["url"]), []).append(row)
    hits_n = hits_rows = 0
    for root in roots:
        for r in load_csv(root / "serp-hits.csv"):
            one = (by_url.get(r.get("key") or "") or by_url.get(norm_url(r.get("url") or ""))
                   or by_url.get(host(r.get("url") or "")))
            for row in ([one] if one else []) + [x for x in by_queue.get(norm_url(r.get("url") or ""), []) if x is not one]:
                hits_n, hits_rows = attach_hit(row, r, hits_n, hits_rows)
    for row in rows:
        row["serp"].sort(key=lambda x: (int(x["position"]) if x["position"].isdigit() else 999, x["geo"], x["query"]))

    # Отзыв жалобы: strike/withdrawals.csv (или withdrawals.csv в корне среза), дата в колонке withdrawn —
    # пустая, если отзыв запущен, но день не записан.
    withdrawn = {}
    for root in roots:
        for p in (root / "strike" / "withdrawals.csv", root / "withdrawals.csv"):
            for r in load_csv(p):
                withdrawn[r["domain"]] = {"date": r.get("withdrawn") or ""}
    for row in rows:
        row["withdrawn"] = withdrawn.get(row["domain"])

    # Снятые: отчёт Corsearch domains.csv в срезе (колонка taken_down), дата — из имени среза.
    # Если по домену запущен отзыв жалобы, метку «снят» не ставим: статус отзыва остаётся.
    removed = {}
    for root in roots:
        for r in load_csv(root / "domains.csv"):
            if r.get("taken_down") == "True":
                removed[norm_url(r["domain_name"])] = {"date": root.name[:10]}  # домен или адрес страницы
    for row in rows:
        hit = removed.get(row["domain"]) or (removed.get(norm_url(row["url"])) if row["url"] else None)
        row["removed"] = None if row["withdrawn"] else hit

    # Обратная связь: «через этот домен снято N роликов в пакете».
    through = {}
    for row in rows:
        if row["video"] and row["video"]["accepted"]:
            for h in row["via"]:
                through.setdefault(h, []).append(row["domain"])
    for row in rows:
        row["through"] = through.get(row["domain"], [])

    rows.sort(key=lambda x: x["domain"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"rows": rows, "classes": CLASSES}, ensure_ascii=False), encoding="utf-8")
    acc = sum(1 for x in rows if x["video"] and x["video"]["accepted"])
    pages = sum(1 for x in rows if x["page"])
    wd = sum(1 for x in rows if x["withdrawn"])
    rm = sum(1 for x in rows if x["removed"])
    qrows = sum(1 for x in rows if x["queue"] and x["kind"] != "checked")
    ch = sum(1 for x in rows if x["kind"] == "checked")
    lv = sum(1 for x in rows if x["live_check"])
    print(f"{len(rows)} строк, роликов в пакете {acc}, сохранённых страниц {pages}, отзывов {wd}, снято {rm}, "
          f"очередь отдела {queued} адресов → {qrows} строк + {ch} проверенных без сноса, наших проверок {lv}, "
          f"в выдаче {hits_n} попаданий у {hits_rows} строк → {out}")
    miss = sorted(set(removed) - {x["domain"] for x in rows} - {norm_url(x["url"]) for x in rows if x["url"]})
    if miss:
        print(f"снятых нет в списке на снос: {len(miss)} — {', '.join(miss)}")


if __name__ == "__main__":
    main()
