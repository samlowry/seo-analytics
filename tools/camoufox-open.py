"""Открыть страницы Camoufox без окна, когда Chrome упёрся в Cloudflare, капчу или 403.

    PROXY=http://127.0.0.1:7892 OUT=<папка> \\
        uv run -q --with 'camoufox[geoip]' python tools/camoufox-open.py <url> [<url> …]

PROXY — выход Протона из страны, выбранной `geo-browser <cc>` (без PROXY — прямой выход).
Для каждой страницы: конечный адрес, заголовок, число упоминаний Mostbet, внешние ссылки,
снимок экрана и HTML в OUT. Капчу не решает: что показали, то и записано.
"""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from camoufox.sync_api import Camoufox

BRAND = re.compile(r"m[o0]st[\s_-]?bet|мост[\s_-]?бет", re.I)
OUT = Path(os.environ.get("OUT", "camoufox-out"))
OUT.mkdir(parents=True, exist_ok=True)
proxy = {"server": os.environ["PROXY"]} if os.environ.get("PROXY") else None


def slug(u: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", re.sub(r"^https?://", "", u), flags=re.I)[:80]


results = []
with Camoufox(headless=True, proxy=proxy, geoip=bool(proxy), humanize=True) as browser:
    for url in sys.argv[1:]:
        page = browser.new_page()
        rec = {"url": url, "error": ""}
        try:
            resp = page.goto(url, referer="https://www.google.com/", timeout=60000, wait_until="domcontentloaded")
            rec["status"] = resp.status if resp else None
            # Проверка Cloudflare решается сама за 5–15 с — ждём, пока заголовок перестанет быть заглушкой.
            for _ in range(40):  # до минуты
                if not re.search(r"just a moment|attention required|client challenge|один момент|प्रतीक्षा|un momento|chwileczk|moment", page.title(), re.I):
                    break
                page.wait_for_timeout(1500)
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception as e:  # noqa: BLE001 — записать и идти дальше
            rec["error"] = str(e)[:150]
        html = page.content()
        text = page.evaluate("() => document.body ? document.body.innerText : ''")
        own = urlsplit(page.url).hostname or ""
        links = page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => [a.href, (a.innerText || a.querySelector('img')?.alt || '').trim().slice(0, 80)])")
        rec.update(final=page.url, title=page.title()[:140], words=len(text.split()),
                   brand_text=len(BRAND.findall(text)), brand_html=len(BRAND.findall(html)),
                   ext_links=[[h, t] for h, t in links if h.startswith("http") and (urlsplit(h).hostname or "") != own][:80],
                   brand_snippets=[re.sub(r"\s+", " ", text[max(0, m.start() - 80):m.end() + 80]) for m in BRAND.finditer(text)][:5])
        base = OUT / slug(url)
        base.with_suffix(".camoufox.html").write_text(html, encoding="utf-8")
        try:
            page.screenshot(path=str(base.with_suffix(".camoufox.png")), timeout=10000)
        except Exception:  # noqa: BLE001 — снимок не обязателен (шрифты могут не догрузиться)
            pass
        page.close()
        results.append(rec)
        print(json.dumps({k: rec[k] for k in ("url", "status", "final", "title", "words", "brand_text", "error") if k in rec}, ensure_ascii=False), flush=True)

(OUT / "camoufox.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
