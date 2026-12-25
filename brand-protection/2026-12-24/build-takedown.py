#!/usr/bin/env python3
"""Lists of this slice, from the accepted evidence videos (evidence/results.jsonl), the plans and the gate (gate.tsv).

takedown-send.csv — new targets, the columns the evidence panel reads (tools/evidence-panel/build_index.py):
  domain — the site, or for a page (kind=url) the page's key in results.jsonl; url — the page's address;
  kind — site: take the domain down, url: take only that page down (Behance, a hacked site);
  key — the video's key in results.jsonl when it differs from domain (a site recorded from one of its pages), else empty.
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
PLACE = {"behance.net": "Страница Behance", "sports.ru": "Страница портала sports.ru"}
# Ролик записан со страницы, но в снос идёт весь домен: ключ ролика → (заметка, причина).
# covidbrno.cz: 25.12.2026 из CZ любой путь домена отдаёт 301 на lazneizra.cz — это не одна взломанная страница.
SITE_FROM_PAGE = {
    "covidbrno_cz_product_germivir_premium": (
        "Весь домен covidbrno.cz по любому пути отдаёт 301 на lazneizra.cz (проверено 25.12.2026 из CZ), "
        "оттуда кнопки ведут на казино Mino Casino и Win Beast. Ролик записан со страницы /product/germivir-premium/ "
        "и кончился на Win Beast ({end}).",
        "весь домен — 301 на lazneizra.cz, оттуда кнопки на Mino Casino и Win Beast"),
}

# Нарушители из выдачи (прототип 2026-12-24-serp-violators): своя заметка вместо шаблона «под именем Mostbet».
SERP_NOTE = {
    "sports_ru_betting_ratings_mostbet_com": (
        "Карточка Mostbet в рейтинге букмекеров sports.ru. Ссылки с подписью Mostbet (логотип, «Перейти на сайт», бонус) "
        "ведут через click.ppmelbet.ru на Melbet ({end}). Портал целиком не нарушитель — снос по адресу страницы. "
        "Домен sports.ru в базе Corsearch с меткой Irrelevant.",
        "кнопки Mostbet на странице ведут на Melbet"),
    "sports_ru_betting_ratings_mostbet_com_feedbacks": (
        "Отзывы о Mostbet на sports.ru, 5-е место из KZ по «отзывы mostbet» и «мостбет отзывы». Логотип с подписью «Бонус… от "
        "MOSTBET», «Забрать бонус» и «Перейти на сайт» ведут через click.ppmelbet.ru на Melbet ({end}). Портал целиком "
        "не нарушитель — снос по адресу страницы.",
        "кнопки Mostbet на странице ведут на Melbet"),
    "betonmobile.ru": (
        "Обзорник, страница «Промокод Mostbet 2026», 1-е место из KZ по «mostbet промокод». Кнопка «Сайт» у Mostbet "
        "открывает окно «Betonmobile не сотрудничает с этим букмекером» с Winline, PARI и Мелбет; на той же странице "
        "промокод и подарок Melbet. Ролик: ссылка подарка Melbet в шапке (на компьютере скрыта, нажата скриптом) → "
        "{end}.",
        "обзор Mostbet уводит на Melbet, Winline, PARI"),
}
# Нарушители без принятого ролика: сайт закрыт защитой от ботов, капчи не решаем.
NO_VIDEO = [
    {"key": "inka_bet_mostbet_bono_bienvenida", "url": "https://inka.bet/mostbet-bono-bienvenida/",
     "title": "«MostBet bono de bienvenida», 10-е место из AR по «mostbet bono de bienvenida»"},
    {"key": "inka_bet_mostbet_10_mejores_juegos_tragamonedas", "url": "https://inka.bet/mostbet-10-mejores-juegos-tragamonedas/",
     "title": "«Los 10 mejores juegos de tragamonedas en MostBet», 4-е место из AR по «mostbet tragamonedas»"},
]
INKA_NOTE = ("Статья на сайте Inka Bet: {title}. Ссылок на Mostbet нет: «Regístrate» ведёт на сам Inka Bet, баннеры — "
             "на 1xBet, 22bet, LeBull (проверено 24.12.2026 из AR). Снос по адресу: сайт — сам Inka Bet (оператор или его "
             "аффилиат), домен целиком — решение владельца. Ролика нет: 25.12 сайт отдаёт «Access denied» из AR и Перу.")

rows = []
for r in res:
    if str(r.get("accepted")) != "True":
        continue
    p = plans.get(r["key"], {})
    ug = gate.get(r.get("url") or "")
    site_from_page = SITE_FROM_PAGE.get(r["key"])
    kind = "url" if not site_from_page and (r.get("category") == "url_page" or (ug and ug["kind"] == "url")) else "site"
    g = (ug if kind == "url" else gate.get(r["domain"]) or ug) or {}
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
    if site_from_page:
        note, reason = site_from_page[0].format(end=end), site_from_page[1]
    if r["key"] in SERP_NOTE:
        note, reason = SERP_NOTE[r["key"]][0].format(end=end), SERP_NOTE[r["key"]][1]
    note += f" Записано из {g.get('geo', '')}."
    rows.append({"domain": r["key"] if kind == "url" else r["domain"], "url": r.get("url") if kind == "url" else "",
                 "key": r["key"] if kind == "site" and r["key"] != r["domain"] else "",
                 "kind": kind, "geo": g.get("geo", ""), "category": r.get("category"), "check": "True",
                 "checker_confidence": "", "checker_note": note, "violation": "", "class_confidence": "",
                 "reason": reason, "brand_at_end": brand, "final_url": r.get("final_url", ""),
                 "not_in_corsearch": str(g.get("in_corsearch") != "True"), "sent_to_corsearch": ""})
for x in NO_VIDEO:
    rows.append({"domain": x["key"], "url": x["url"], "key": "", "kind": "url", "geo": "AR", "category": "mb_page_other",
                 "check": "True", "checker_confidence": "", "checker_note": INKA_NOTE.format(title=x["title"]),
                 "violation": "", "class_confidence": "", "reason": "статья Mostbet уводит на Inka Bet, 1xBet, 22bet, LeBull",
                 "brand_at_end": "1xBet", "final_url": "https://1xlite-05462.com/es/registration?tag=d_2682021m_97c_",
                 "not_in_corsearch": "True", "sent_to_corsearch": ""})
rows.sort(key=lambda x: (x["kind"], x["url"] or x["domain"]))
with open(D / "takedown-send.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

RESEND = [("mostbet.de.com", "strike 2026-09-28", "Behance 221424805 → mostbet.de.com → log.mostbett.de → Boomerang"),
          ("mostbetdeutschland.de", "strike 2026-09-28", "кнопки через log.mostbett.de → Boomerang (скан из AR 24.12)"),
          ("mostbet.fyi", "strike 2026-09-28", "Behance 214937219 → mostbet.fyi → Fairplay; кнопки сайта → Allpanel, Fairplay, Indibet"),
          ("mostbet-czechia.cz", "sent 2026-11-23", "с чешского IP кнопки ведут на Kingmaker (скан из CZ 24.12)"),
          ("mostbett.de", "strike 2026-09-28", "трекер log.mostbett.de: через него кнопки mostbet.de.com и mostbetdeutschland.de "
           "и Behance 221424805 ведут на Boomerang (видео 24.12)"),
          ("mostbet.com.bo", "strike 2026-09-28", "выдача AR 24.12: 6-е место по «mostbet iniciar sesion»; все 9 кнопок через "
           "mostbet.com.bo/play ведут на 888Starz (проверено живьём из AR 24.12)")]
with open(D / "resend.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["domain", "geo", "sent_before", "still_live_24_12"])
    for d, s, why in RESEND:
        w.writerow([d, gate.get(d, {}).get("geo", ""), s, why])
print(len(rows), "new:", sum(x["kind"] == "site" for x in rows), "sites,", sum(x["kind"] == "url" for x in rows),
      "pages;", len(RESEND), "resend")
