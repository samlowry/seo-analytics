#!/usr/bin/env python3
"""Второй заход по обзорникам: браузер (Camoufox, без окна) из страны сайта, до 8 страниц, с раскруткой редирект-ссылок.

python3 tools/reviewer-browser.py <папка reviewers> CC=site,site CC=site ...   — страны по одной; пул geo-pool поднят.
Выход: browser-<CC>.jsonl в формате http.jsonl, у ссылок добавлено поле end — куда привела.
"""
import asyncio, csv, importlib.util, json, random, subprocess, sys, time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
HERE = Path(__file__).resolve().parent

def mod(n):
    s = importlib.util.spec_from_file_location(n.replace("-", "_"), HERE / f"{n}.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m

def links_js():
    import re
    return re.search(r'LINKS_JS = r?"""(.*?)"""', (HERE / "serp-chain.py").read_text(), re.S)[1]

GO2 = __import__("re").compile(r"/promo[a-z]+/?$|/t/goto/|/ir/|//go\.|redir", __import__("re").I)

async def run(d, cc, port, hosts, out_name=None):
    from camoufox.async_api import AsyncCamoufox
    import types
    src = (HERE / "reviewer-cross.py").read_text().replace("asyncio.run(main(sys.argv[1]))", "")
    rc = types.ModuleType("rc"); exec(compile(src, "rc", "exec"), rc.__dict__)
    starts = dict(l.rstrip("\n").split("\t") for l in open(d / "sites.tsv")); todo = []
    allp = list(csv.DictReader(open(d / "pages.csv")))
    for h in hosts:
        us = [r["url"] for r in allp if r["site"] == h and "/comment-" not in r["url"] and "/complaints" not in r["url"] and urlsplit(r["url"]).path not in ("", "/")]
        random.seed(int(__import__("os").environ.get("SEED", 7)))
        us = [starts[h]] + random.sample([u for u in us if u != starts[h]], min(7, len([u for u in us if u != starts[h]])))
        todo += [(h, u) for u in us]
    todo = [t for i in range(8) for t in [x for x in todo if [y for y in todo if y[0] == x[0]].index(x) == i]]  # чередовать сайты
    LJ = links_js(); out = open(d / f"{out_name or 'browser'}-{cc}.jsonl", "w"); t0 = time.time(); seen = {}; done = Counter()
    async with AsyncCamoufox(headless=True, geoip=True, proxy={"server": f"socks5://127.0.0.1:{port}"}, block_images=True, i_know_what_im_doing=True) as b:
        ctx = await b.new_context(ignore_https_errors=True); sem = asyncio.Semaphore(6)
        async def end(u):
            if u not in seen:
                try:
                    r = await ctx.request.get(u, timeout=12000, max_redirects=10); seen[u] = f"{r.status} {r.url[:200]}"
                except Exception as e: seen[u] = "ERR " + str(e).split("\n")[0][:120]
            return seen[u]
        async def one(h, u):
            async with sem:
                pg = await ctx.new_page(); code, html, fin, js = "err", "", u, []
                try:
                    r = await pg.goto(u, wait_until="domcontentloaded", timeout=25000, referer="https://www.google.com/")
                    for _ in range(4): await pg.wait_for_timeout(900); await pg.mouse.wheel(0, 2500)
                    code, html, fin = r.status if r else 0, await pg.content(), pg.url
                    js = await pg.evaluate(LJ)
                    if code in (403, 503): await pg.wait_for_timeout(6000); html = await pg.content(); code = f"{code}+"
                except Exception as e: code = type(e).__name__
                finally: await pg.close()
            h1, ti, ls = rc.parse(html, fin, h) if html else ("", "", [])
            have = {l["u"] for l in ls}
            for x in js:
                ext = not rc.base(urlsplit(x["href"]).hostname).endswith(h)
                if x["href"][:300] in have or rc.SOC.search(urlsplit(x["href"]).netloc) or not (ext or GO2.search(x["href"]) or rc.RED.search(x["href"])): continue
                have.add(x["href"][:300]); ls.append({"u": x["href"][:300], "ext": ext, "t": x["text"][:80], "alt": "", "ctx": (x.get("head") or "")[:200]})
            for l in ls: l["b"] = rc.brand(l)
            go = [l for l in ls if rc.RED.search(l["u"]) or GO2.search(l["u"])][:14]
            await asyncio.gather(*(asyncio.wait_for(fill(l), 15) for l in go), return_exceptions=True)
            out.write(json.dumps({"site": h, "url": u, "code": code, "final": fin, "h1": h1, "title": ti, "foreign": sorted({l["b"] for l in ls} - {"mostbet", "?"}), "unk": sum(l["b"] == "?" for l in ls), "links": ls}, ensure_ascii=False) + "\n"); out.flush(); done[h] += 1
        async def fill(l): l["end"] = await end(l["u"])
        try: await asyncio.wait_for(asyncio.gather(*(one(*t) for t in todo), return_exceptions=True), 110)
        except TimeoutError: print(cc, "предел 110 с")
    print(cc, f"{sum(done.values())}/{len(todo)}", dict(done), round(time.time() - t0), "с", flush=True)

if __name__ == "__main__":
    if sys.argv[1] == "--one":
        asyncio.run(run(Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), sys.argv[5].split(","), sys.argv[6] if len(sys.argv) > 6 else None))
    else:
        import urllib.request
        P = mod("geo-pool").ports()
        name = "browser"
        for a in sys.argv[2:]:
            if a.startswith("--out="): name = a[6:]; continue
            cc, hs = a.split("="); port = None
            for n in (cc, cc + "-2"):
                if n not in P: continue
                op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{P[n]}"}))
                for _ in range(2):
                    try:
                        if json.loads(op.open("http://ip-api.com/json/?fields=countryCode", timeout=12).read())["countryCode"] == cc: port = P[n]; break
                    except Exception: time.sleep(1)
                if port: break
            if not port: print(cc, "нет выхода из страны", flush=True); continue
            subprocess.run(["uv", "run", "-q", "--with", "camoufox[geoip]", "--with", "aiohttp", "--with", "selectolax<1", "python", __file__, "--one", sys.argv[1], cc, str(port), hs, name], timeout=170)
