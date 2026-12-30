#!/usr/bin/env python3
"""Есть ли на страницах про Mostbet кнопки на чужие бренды: до 15 страниц с сайта, обычным HTTP.

uv run --with aiohttp --with 'selectolax<1' python tools/reviewer-cross.py <папка reviewers>
Выход: http.jsonl — страница, код, h1/title, ссылки на редиректы и внешние адреса с подписью.
"""
import asyncio, csv, json, random, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import aiohttp
from selectolax.parser import HTMLParser

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36", "Accept-Language": "en,ru;q=0.8"}
MB = re.compile(r"most-?bet|мос?тбет", re.I)
BR = re.compile(r"1x-?bet|1xbit|1xslots|1-?win\b|melbet|мелбет|22-?bet|betwinner|megapari|paripesa|linebet|parimatch|париматч|\bpari\b|\bпари\b|to_pari|/pari|leon|леон\b|fonbet|фонбет|winline|винлайн|olimp-?bet|олимпбет|olimp|betcity|бетсити|bet-?boom|бетбум|marathon|марафон|ligastavok|лига ставок|tennisi|тенниси|zenit|baltbet|балтбет|ubet|pin-?up|pinco|vavada|bc\.?game|stake\b|bet365|bet-?andreas|betandyou|fast-?pari|winwin|888starz|spinbetter|gg-?bet|unibet|william-?hill|pokerstars|netbet|mystake|betsson|bwin|betway|dafabet|parik24|10cric|rajabets|4rabet|crickex|jeetbuzz|baji|babu88|krikya|jaya9|glory|yyy|maxim99|uwin33|betgoat|winningz|instantcasino|iwild|29win|playgrand|kudos|mega medusa|magical spin|island reels|bets\.io|slotsplus|sun palace|vox casino|xon\b|codere|caliente|rushbet|betano|novibet|spinmama|betus|jet10|europa777|qzino|fieryplay|grande vegas|slotland|slotastic|jackpot wheel|casino[- ]?x\b|joycasino|melostavki|kolobet|kingmidas|20bet|ivibet|bizbet|dbbet|coldbet|helabet|sportsbet|betfair|betobet|rabona|cobrabet|yonibet|tonybet|cloudbet|jetton|lucky ?block|wildz|bitstarz|lex casino|fresh casino|izzi|volna|\bsol casino|\bpm\b|ggpoker|getlucky|royal panda|leovegas|casumo|7bit|katsubet|boomerang|betbeast|betlabel|vegas", re.I)
RED = re.compile(r"/(go|goto|visit|out|outgoing|links?|ref|refer|trk|track|launch|getbonus|get-bonus|get_bonus|play|redirect|redir|r|to|aff|partner|claim|claim-bonus|bonus-link|click|site|goto-site|recommends|casino-?go)[/_.?-]|link_to|go-default|refpa|affiliat|[?&](tag|btag|stag|pid|affid|aff|mid)=", re.I)
SOC = re.compile(r"facebook|twitter|//x\.com|t\.me|telegram|instagram|youtube|google|apple\.com|linkedin|pinterest|whatsapp|vk\.com|ok\.ru|wa\.me|gamblingtherapy|begambleaware|gamcare|trustpilot|dmca|schema\.org|w3\.org|yandex|gravatar|wp-content|cloudflare|reddit|tiktok|viber|discord", re.I)
base = lambda h: (h or "").lower().removeprefix("www.")

def parse(html, url, host):
    t = HTMLParser(html)
    h1 = t.css_first("h1"); ti = t.css_first("title")
    out = {}
    for sel in ("script", "style", "noscript"):
        for n in t.css(sel): n.decompose()
    for n in t.css("a, button, [data-href], [data-url], [data-link], [onclick]"):
        for k, v in n.attributes.items():
            if not v or k in ("class", "style", "id", "src", "srcset", "content"): continue
            for m in re.findall(r"https?://[^\s'\"<>]+|(?:^|(?<=['\"]))/[^\s'\"<>]+", v) or ([v] if k == "href" else []):
                try: u = urljoin(url, m); su = urlsplit(u)
                except ValueError: continue
                if not su.scheme.startswith("http") or SOC.search(su.netloc): continue
                ext = not base(su.hostname).endswith(host)
                if not (ext or RED.search(unquote(su.path) + "?" + su.query)): continue
                txt = re.sub(r"\s+", " ", n.text(deep=True) or "").strip()[:80]
                img = n.css_first("img"); 
                alt = (img.attributes.get("alt") or "")[:60] if img else ""
                par = n.parent; ctx = ""
                for _ in range(4):
                    if par is None or par.tag in ("body", "html", "main"): break
                    c = re.sub(r"\s+", " ", par.text(deep=True) or "").strip()
                    a = " ".join((i.attributes.get("alt") or "") for i in par.css("img")[:3])
                    if len(c) > 400: break
                    ctx = (a + " " + c)[:200]; par = par.parent
                out[u] = {"u": u[:300], "ext": ext, "t": txt, "alt": alt, "ctx": ctx}
    return (h1.text(strip=True)[:150] if h1 else ""), (ti.text(strip=True)[:150] if ti else ""), list(out.values())

def brand(l):
    """чужой бренд в адресе, подписи или в карточке вокруг кнопки"""
    for part in (unquote(l["u"]), l["t"] + " " + l["alt"], l["ctx"]):
        m = BR.search(part)
        if m: return m[0].lower()
        if MB.search(part): return "mostbet"
    return "?"

async def main(d):
    d = Path(d); by = defaultdict(list)
    starts = dict(l.rstrip("\n").split("\t") for l in open(d / "sites.tsv"))
    for r in csv.DictReader(open(d / "pages.csv")): by[r["site"]].append(r["url"])
    todo = {}
    for h, us in by.items():
        us = [u for u in us if base(urlsplit(u).hostname) == h or h in u]
        if len(us) > 15:
            random.seed(7); us = [starts[h]] + random.sample([u for u in us if u != starts[h]], 14)
        todo[h] = us
    out = open(d / "http.jsonl", "w"); t0 = time.time(); agg = defaultdict(Counter)
    async with aiohttp.ClientSession(headers=UA, max_field_size=65536) as s:
        sem = asyncio.Semaphore(60)
        async def one(h, u, hs):
            async with sem, hs:
                try:
                    async with s.get(u, timeout=aiohttp.ClientTimeout(total=20), ssl=False) as r:
                        code, html, fin = r.status, (await r.read()).decode("utf-8", "replace"), str(r.url)
                except Exception as e: code, html, fin = type(e).__name__, "", u
            h1, ti, ls = parse(html, fin, h) if html else ("", "", [])
            for l in ls: l["b"] = brand(l)
            fr = sorted({l["b"] for l in ls} - {"mostbet", "?"})
            out.write(json.dumps({"site": h, "url": u, "code": code, "final": fin, "h1": h1, "title": ti, "foreign": fr, "unk": sum(l["b"] == "?" for l in ls), "links": ls}, ensure_ascii=False) + "\n")
            agg[h]["cross" if fr else ("ok" if code == 200 else "fail")] += 1
        async def site(h, us):
            hs = asyncio.Semaphore(3); await asyncio.gather(*(one(h, u, hs) for u in us))
        try: await asyncio.wait_for(asyncio.gather(*(site(h, us) for h, us in todo.items())), 100)
        except TimeoutError: print("предел 100 с — остаток не проверен")
    out.close()
    for h in sorted(todo): print(f"{h:30} всего {len(by[h]):4} взято {len(todo[h]):3}", dict(agg[h]))
    print(round(time.time() - t0), "с")

asyncio.run(main(sys.argv[1]))
