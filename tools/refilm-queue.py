#!/usr/bin/env python3
"""Очередь пересъёмки доказательств: нарушители скана 2026-09-28, которых не подали в Corsearch, со страной сайта.

Ролики 22–23.10 снимались только с сербского IP. Сайт, который подменяет кнопку по стране посетителя, сербу
показывает чистую витрину (mostbet-co.com: из Сербии кнопки ведут на Mostbet, из Колумбии — на TikiTaka).
Здесь каждому сайту ставится страна, из которой его снимать заново.

Страна — по сигналам, которые сайт даёт сам: ccTLD и имя домена, язык страницы, валюта, телефонный код, название
страны в тексте, hreflang. Каждый сигнал добавляет очки стране; побеждает страна с отрывом. Без отрыва — `?`,
такие сайты разбирает судья по выдержке страницы (geo_source=judge).

Запуск:
  python3 tools/refilm-queue.py <срез 2026-09-28> <out.csv>
"""
import collections
import csv
import gzip
import json
import re
import sys
from pathlib import Path

csv.field_size_limit(sys.maxsize)
ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
SCAN = ROOT / "brand-scan"

CCTLD = {t: t.upper() for t in "pl cz de kz uz az kg md pk bd np lk tr br mx ar cl pe pt es ru ua by hu gr ro eg ma tn sa ae jp vn th id ph ca nz au fr it ie at ch sk lv lt ee fi se no dk nl be am ge tj tm mn ng ke gh za sn ci cm ir iq jo lb bg rs hr si ba me mk al cy uy py bo ec ve cr gt hn sv ni pa do kr cn tw hk sg my mm kh la".split()}
CCTLD.update({"uk": "GB"})
GENERIC_TLD_LIKE = {"co", "me", "io", "ai", "tv", "cc", "in", "ws", "to", "fm", "gg", "la", "ly", "sh", "st", "is", "it"}
# В имени домена: mostbet-pl, mostbetbd, kazakhstan…
NAME = {"poland": "PL", "polska": "PL", "polsk": "PL", "czech": "CZ", "cesk": "CZ", "kazakh": "KZ", "qazaq": "KZ", "qaz": "KZ",
        "uzbek": "UZ", "ozbek": "UZ", "azer": "AZ", "kyrgyz": "KG", "moldov": "MD", "pakistan": "PK", "india": "IN",
        "bangla": "BD", "nepal": "NP", "srilanka": "LK", "turk": "TR", "brasil": "BR", "brazil": "BR", "colombia": "CO",
        "mexic": "MX", "argentin": "AR", "chile": "CL", "peru": "PE", "portug": "PT", "espan": "ES", "russia": "RU",
        "rossi": "RU", "ukrain": "UA", "hungar": "HU", "magyar": "HU", "greece": "GR", "egypt": "EG", "maroc": "MA",
        "morocc": "MA", "german": "DE", "deutsch": "DE", "japan": "JP", "vietnam": "VN", "thai": "TH", "indonesia": "ID",
        "philip": "PH", "pilipinas": "PH", "canada": "CA", "nigeria": "NG", "kenya": "KE", "romania": "RO", "srbija": "RS",
        "tajik": "TJ", "malaysia": "MY", "ghana": "GH", "france": "FR", "ital": "IT"}
SHORT = {"pl": "PL", "cz": "CZ", "kz": "KZ", "uz": "UZ", "az": "AZ", "kg": "KG", "md": "MD", "pk": "PK", "bd": "BD", "np": "NP",
         "tr": "TR", "br": "BR", "mx": "MX", "cl": "CL", "pe": "PE", "pt": "PT", "ru": "RU", "ua": "UA", "hu": "HU", "gr": "GR",
         "eg": "EG", "ma": "MA", "de": "DE", "jp": "JP", "vn": "VN", "th": "TH", "ph": "PH", "ng": "NG", "ke": "KE", "ro": "RO",
         "tj": "TJ", "my": "MY", "gh": "GH", "lk": "LK", "co": "CO", "ar": "AR", "in": "IN", "es": "ES", "it": "IT", "fr": "FR"}
# Язык страницы → страны, где на нём говорят (один язык однозначен — сильный сигнал, несколько — слабый)
LANG = {"pl": ["PL"], "cs": ["CZ"], "sk": ["SK"], "hu": ["HU"], "pt": ["BR", "PT"], "es": ["AR", "MX", "CO", "CL", "PE", "ES"],
        "kk": ["KZ"], "uz": ["UZ"], "az": ["AZ"], "ky": ["KG"], "ro": ["MD", "RO"], "tr": ["TR"], "bn": ["BD"], "ur": ["PK"],
        "hi": ["IN"], "ne": ["NP"], "de": ["DE", "AT"], "el": ["GR"], "uk": ["UA"], "ja": ["JP"], "vi": ["VN"], "th": ["TH"],
        "id": ["ID"], "fr": ["FR", "MA"], "ar": ["MA", "EG"], "it": ["IT"], "fi": ["FI"], "sv": ["SE"], "nl": ["NL"],
        "tg": ["TJ"], "ms": ["MY"], "si": ["LK"], "sr": ["RS"], "bg": ["BG"], "lv": ["LV"], "lt": ["LT"], "et": ["EE"]}
CURRENCY = [("KZ", r"₸|\btenge\b|\bтенге\b|\bKZT\b"), ("IN", r"₹|\bINR\b|\brupees?\b(?!.*pakistan)"), ("BD", r"৳|\bBDT\b|\btaka\b|টাকা"),
            ("PK", r"\bPKR\b|\bRs\.?\s?\d"), ("PL", r"\bzł\b|\bPLN\b|złotych"), ("CZ", r"\bKč\b|\bCZK\b|korun"),
            ("BR", r"R\$|\bBRL\b|\breais\b"), ("RU", r"₽|\bRUB\b|\bруб(?:лей|\.)"), ("AZ", r"₼|\bAZN\b|\bmanat\b"),
            ("UZ", r"\bUZS\b|\bso['ʻ’]?m\b|\bсўм\b"), ("KG", r"\bKGS\b|\bсом\b"), ("MD", r"\bMDL\b|\blei\b"),
            ("TR", r"₺|\bTRY\b"), ("HU", r"\bHUF\b|\bFt\b|forint"), ("UA", r"₴|\bUAH\b|\bгрн\b"), ("NP", r"\bNPR\b"),
            ("MX", r"\bMXN\b"), ("AR", r"\bARS\b"), ("CO", r"\bCOP\b"), ("CL", r"\bCLP\b"), ("PE", r"\bPEN\b|\bS/\s?\d"),
            ("EG", r"\bEGP\b"), ("MA", r"\bMAD\b|\bdirham"), ("NG", r"₦|\bNGN\b|\bnaira\b"), ("KE", r"\bKES\b|\bKSh\b"),
            ("LK", r"\bLKR\b"), ("TJ", r"\bTJS\b|\bсомон"), ("JP", r"¥|\bJPY\b"), ("VN", r"₫|\bVND\b"), ("TH", r"฿|\bTHB\b"),
            ("PH", r"₱|\bPHP\b"), ("ID", r"\bIDR\b|\bRp\s?\d"), ("GH", r"\bGHS\b|\bcedi"), ("MY", r"\bMYR\b|\bRM\s?\d")]
PHONE = {"48": "PL", "420": "CZ", "998": "UZ", "994": "AZ", "996": "KG", "373": "MD", "92": "PK", "880": "BD", "91": "IN",
         "977": "NP", "90": "TR", "55": "BR", "52": "MX", "54": "AR", "56": "CL", "51": "PE", "57": "CO", "351": "PT",
         "34": "ES", "380": "UA", "36": "HU", "30": "GR", "20": "EG", "212": "MA", "49": "DE", "81": "JP", "84": "VN",
         "66": "TH", "62": "ID", "63": "PH", "234": "NG", "254": "KE", "40": "RO", "992": "TJ", "60": "MY", "233": "GH", "94": "LK"}
COUNTRY_WORDS = [("PL", r"\bPolsk[aiecę]\w*|\bPoland\b"), ("CZ", r"\bČesk[áéoý]\w*|\bCzech"), ("KZ", r"Казахстан|Qazaqstan|Kazakhstan"),
                 ("UZ", r"Узбекистан|O['ʻ’]zbekiston|Uzbekistan"), ("AZ", r"Azərbaycan|Azerbaijan|Азербайджан"),
                 ("KG", r"Кыргызстан|Киргизи|Kyrgyzstan"), ("MD", r"Moldova|Молдов"), ("PK", r"\bPakistan"), ("IN", r"\bIndia\b|भारत"),
                 ("BD", r"Bangladesh|বাংলাদেশ"), ("NP", r"\bNepal"), ("TR", r"Türkiye|Turkey"), ("BR", r"\bBrasil\b|\bBrazil"),
                 ("MX", r"\bMéxico\b|\bMexico\b"), ("AR", r"\bArgentina"), ("CL", r"\bChile\b"), ("PE", r"\bPerú\b|\bPeru\b"),
                 ("CO", r"\bColombia"), ("PT", r"\bPortugal"), ("ES", r"\bEspaña\b"), ("RU", r"\bРосси[ия]\b|\bРФ\b"),
                 ("UA", r"Україн|Украин"), ("HU", r"Magyarország"), ("EG", r"\bEgypt|مصر"), ("MA", r"\bMaroc\b|\bMorocco|المغرب"),
                 ("DE", r"\bDeutschland\b"), ("NG", r"\bNigeria"), ("KE", r"\bKenya"), ("TJ", r"Таджикистан|Тоҷикистон"),
                 ("LK", r"Sri Lanka"), ("JP", r"日本"), ("VN", r"Việt Nam"), ("TH", r"ประเทศไทย"), ("PH", r"Philippines"),
                 ("ID", r"\bIndonesia"), ("MY", r"\bMalaysia"), ("GH", r"\bGhana")]
CURRENCY = [(c, re.compile(p, re.I)) for c, p in CURRENCY]
COUNTRY_WORDS = [(c, re.compile(p)) for c, p in COUNTRY_WORDS]
PHONE_RE = re.compile(r"\+\s?(\d{2,3})[\s\-()]?\d")
HREFLANG_RE = re.compile(r'hreflang=["\']?([a-z]{2})-([A-Za-z]{2})', re.I)
TAG_RE = re.compile(r"<script.*?</script>|<style.*?</style>|<[^>]+>", re.S | re.I)


def norm(d):
    return d.lower().strip().removeprefix("https://").removeprefix("http://").split("/")[0].removeprefix("www.")


def domain_votes(d):
    v = collections.Counter()
    parts = d.split(".")
    if len(parts) >= 3 and parts[-2] in ("com", "co", "net", "org", "gov", "edu") and parts[-1] in CCTLD:
        v[CCTLD[parts[-1]]] += 5
    elif parts[-1] in CCTLD and parts[-1] not in GENERIC_TLD_LIKE:
        v[CCTLD[parts[-1]]] += 4
    stem = ".".join(parts[:-1])
    toks = [t for t in re.split(r"[-.\d_]+", stem) if t]
    for t in toks:
        for k, c in NAME.items():
            if t.startswith(k) or (len(t) > len(k) + 2 and k in t and len(k) >= 5):
                v[c] += 4
        if t in SHORT:
            v[SHORT[t]] += 3
        m = re.match(r"(?:mostbet|mosbet|mostbett|mostbets)([a-z]{2,3})$", t)
        if m and m.group(1) in SHORT:
            v[SHORT[m.group(1)]] += 3
    return v


def html_votes(html, lang):
    v = collections.Counter()
    for code in [x for x in re.split(r"[^a-z]+", (lang or "").lower()) if x][:1]:
        cs = LANG.get(code)
        if cs:
            for c in cs:
                v[c] += 4 if len(cs) == 1 else 1.5
    if not html:
        return v
    for lang_cc in HREFLANG_RE.findall(html[:200000]):
        v[lang_cc[1].upper()] += 1
    text = TAG_RE.sub(" ", html[:600000])
    for c, rx in CURRENCY:
        n = len(rx.findall(text))
        if n:
            v[c] += min(4, 1.5 + n * 0.5)
    for code, n in collections.Counter(PHONE_RE.findall(text)).items():
        c = PHONE.get(code) or PHONE.get(code[:2])
        if c and c != "RU" and code not in ("7",):
            v[c] += min(3, 1 + n)
    for c, rx in COUNTRY_WORDS:
        n = len(rx.findall(text))
        if n:
            v[c] += min(4, 1 + n * 0.5)
    return v


def read_html(dom):
    for kind in ("browser", "http", "http-mobile", "http-google-mobile"):
        p = SCAN / "html" / f"{dom}.{kind}.html.gz"
        if p.exists():
            try:
                return gzip.open(p, "rt", errors="replace").read()
            except Exception:
                continue
    return ""


def main():
    send = list(csv.DictReader(open(SCAN / "report" / "takedown-send.csv")))
    struck = {norm(r["domain"]) for r in csv.DictReader(open(ROOT / "strike" / "strike-list.csv"))}
    ev = {}
    for line in open(ROOT / "evidence" / "results.jsonl"):
        o = json.loads(line)
        ev[norm(o["domain"])] = o
    cls = {norm(r["domain"]): r for r in csv.DictReader(open(SCAN / "classified.csv"))}
    rows = []
    for r in send:
        d = norm(r["domain"])
        if d in struck:
            continue
        e = ev.get(d)
        if e and e.get("accepted"):
            continue  # ролик принят, но в страйк не попал — такие разбираются отдельно
        reason = (e or {}).get("reason", "")
        group = "never_filmed" if not e else ("landed_mostbet" if reason.startswith("landed on mostbet") else "failed")
        c = cls.get(d, {})
        votes = domain_votes(d) + html_votes(read_html(d), c.get("lang", ""))
        top = votes.most_common(2)
        geo, src = "?", ""
        if top and top[0][1] >= 4 and (len(top) == 1 or top[0][1] >= top[1][1] * 1.6):
            geo, src = top[0][0], "signals"
        rows.append({"domain": d, "group": group, "category": r["category"], "prev_reason": reason,
                     "lang": c.get("lang", ""), "geo": geo, "geo_source": src,
                     "geo_votes": " ".join(f"{k}:{round(v, 1)}" for k, v in votes.most_common(4)),
                     "title": (c.get("title") or "")[:120], "final_url_scan": r.get("final_url", "")})
    order = {"landed_mostbet": 0, "failed": 1, "never_filmed": 2}
    rows.sort(key=lambda x: (order[x["group"]], x["geo"], x["domain"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    g = collections.Counter(x["group"] for x in rows)
    geo = collections.Counter(x["geo"] for x in rows)
    print(f"{len(rows)} сайтов: {dict(g)}; страна определена у {len(rows) - geo['?']}, без страны {geo['?']}")
    print("по странам:", geo.most_common(40))


if __name__ == "__main__":
    main()
