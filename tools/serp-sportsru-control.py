"""Control for sports.ru (KZ exit, 25.12.2026): on the same /betting/ratings/<bk>/feedbacks/ template, which hosts do the
bookmaker buttons lead to? Answers whether the Melbet links on the Mostbet page are a substitution or a site-wide slot.
  uv run --with 'camoufox[geoip]' python tools/serp-sportsru-control.py      # exit on socks5://127.0.0.1:7892
"""
import asyncio, re, collections, subprocess
from urllib.parse import urlsplit
from camoufox.async_api import AsyncCamoufox
P = ["mostbet-com", "fonbet", "1xbets", "melbetcom", "bet365", "leonbets-leon-com"]
async def main():
    ip = subprocess.run(["curl","-s","-m","15","-x","socks5h://127.0.0.1:7892","https://api.ipify.org"],capture_output=True,text=True).stdout.strip()
    async with AsyncCamoufox(headless=True, geoip=ip, proxy={"server":"socks5://127.0.0.1:7892"}) as b:
        for s in P:
            p = await b.new_page()
            await p.goto(f"https://www.sports.ru/betting/ratings/{s}/feedbacks/", referer="https://www.google.com/", wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(5)
            hs = await p.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => [a.href, (a.innerText||'').trim().slice(0,40)])")
            ext = collections.Counter(urlsplit(h).hostname for h, t in hs if not (urlsplit(h).hostname or '').endswith('sports.ru'))
            bet = {k: v for k, v in ext.items() if re.search(r"bet|click|fon|pari|leon|winline|liga|olimp|marathon|tds|go\.", k or '')}
            print(s, (await p.title())[:50], bet, flush=True)
            await p.close()
asyncio.run(main())
