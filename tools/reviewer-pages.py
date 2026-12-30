#!/usr/bin/env python3
"""Все страницы про Mostbet на сайтах-обзорниках: карты сайта, ссылки со снятой страницы, site: в Google.

uv run --with aiohttp --with 'selectolax<1' python tools/reviewer-pages.py <папка reviewers>
Вход: sites.tsv (сайт, снятая страница). Выход: pages.csv (site, url, sources), found.csv, site-serp.jsonl.
"""
import asyncio, csv, gzip, json, re, subprocess, sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import aiohttp
from selectolax.parser import HTMLParser

MB = re.compile(r"most-?bet|мос?тбет|мост-бет|موست", re.I)
LOC = re.compile(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)", re.I)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"}
ASSET = re.compile(r"\.(png|jpe?g|webp|svg|gif|apk|pdf|css|js)$", re.I)
base = lambda h: (h or "").lower().removeprefix("www.")

async def get(s, url):
    for _ in range(2):
        try:
            async with s.get(url, timeout=aiohttp.ClientTimeout(total=40), ssl=False) as r:
                b = await r.read()
                if b[:2] == b"\x1f\x8b":
                    b = gzip.decompress(b)
                return r.status, b.decode("utf-8", "replace")
        except Exception as e:  # сеть
            err = type(e).__name__
    return err, ""

async def sitemaps(s, host):
    root, seen, pages, st = f"https://{host}/", set(), set(), []
    _, robots = await get(s, root + "robots.txt")
    q = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots) + [root + p for p in ("sitemap.xml", "sitemap_index.xml", "wp-sitemap.xml")]
    while q and len(seen) < 300:
        cur = [u for u in dict.fromkeys(q) if u not in seen][:12]
        if not cur: break
        seen |= set(cur)
        q = [u for u in q if u not in seen]
        for u, (code, txt) in zip(cur, await asyncio.gather(*(get(s, u) for u in cur))):
            locs = [x.replace("&amp;", "&") for x in LOC.findall(txt)]
            st.append((u, code, len(locs)))
            for l in locs:
                (q.append if re.search(r"\.xml(\.gz)?($|\?)", l, re.I) else pages.add)(l)
    return pages, st, len(q)

def links(html, url, host):
    out = set()
    for a in HTMLParser(html).css("a[href]"):
        try:
            u = urljoin(url, (a.attributes.get("href") or "").strip()).split("#")[0]
            su = urlsplit(u)
        except ValueError:
            continue
        if base(su.hostname) == host and (MB.search(unquote(su.path)) or MB.search(a.text(deep=True) or "")):
            out.add(u)
    return out

def norm(u):
    p = urlsplit(u)
    return base(p.hostname) + unquote(p.path).rstrip("/").lower()

GO = re.compile(r"/(go|goto|visit|out|link|ref|trk|launch|getbonus|play|redirect|r)[/_-]|link_to|/wp-json|/feed", re.I)

async def main(d):
    d = Path(d)
    sites = [l.rstrip("\n").split("\t") for l in open(d / "sites.tsv") if l.strip()]
    hosts = [x[0] for x in sites]
    qs = [f"site:{h} {w}" for h in hosts for w in ("mostbet", "мостбет")]
    serp = d / "site-serp.jsonl"
    if not serp.exists():
        (d / "q.txt").write_text("\n".join(qs))
        raw = ""
        for p in ("1", "2"):
            r = subprocess.run(["xmlriver", "google", "--file", str(d / "q.txt"), "--country", "KZ", "--page", p, "--threads", "5", "--json"], capture_output=True, text=True)
            raw += r.stdout; print("xmlriver", p, r.returncode, r.stderr[-300:])
        serp.write_text(raw)
    res = defaultdict(dict)
    def add(h, u, src):
        su = urlsplit(u)
        if base(su.hostname) != h and not base(su.hostname).endswith("." + h): return
        if ASSET.search(su.path) or GO.search(su.path): return
        res[h].setdefault(norm(u), {"url": u, "src": set()})["src"].add(src)
    for l in serp.read_text().splitlines():
        r = json.loads(l)
        h = r["query"].split()[0][5:]
        for x in r.get("results") or []:
            if MB.search(unquote(x["url"])) or MB.search(x.get("title") or ""): add(h, x["url"], "google")
    found = []
    async with aiohttp.ClientSession(headers=UA, max_field_size=65536) as s:
        async def one(h, start):
            (pg, st, left), (code, html) = await asyncio.gather(sitemaps(s, h), get(s, start))
            for u in pg:
                if MB.search(unquote(u)): add(h, u, "sitemap")
            for u in links(html, start, h): add(h, u, "link")
            add(h, start, "filmed")
            found.append([h, code, len(pg), sum(1 for x in st if x[1] == 200 and x[2]), left, len(res[h])])
        await asyncio.gather(*(one(*x) for x in sites))
    with open(d / "pages.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["site", "url", "sources"])
        for h in hosts:
            for v in sorted(res[h].values(), key=lambda v: v["url"]): w.writerow([h, v["url"], " ".join(sorted(v["src"]))])
    with open(d / "found.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["site", "start_status", "sitemap_urls", "sitemaps_ok", "sitemaps_left", "mostbet_pages"]); w.writerows(sorted(found))
    for r in sorted(found): print(*r, dict((k, sum(k in v["src"] for v in res[r[0]].values())) for k in ("sitemap", "google", "link")))

asyncio.run(main(sys.argv[1]))
