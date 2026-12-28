#!/usr/bin/env python3
"""Live probe of the SERP pages a judge could not decide: open each page in Camoufox from the geo's exit (Google as
referer, Cloudflare's "Just a moment" waited out), take the links that carry the Mostbet name or a call to action, and
follow each to where it lands. One line per page in <CC>/probe.jsonl; the page HTML goes to <CC>/probe/<n>.html.gz.

  uv run --with 'camoufox[geoip]' python tools/serp-page-probe.py <slice> KZ hosts.txt --proxy socks5://127.0.0.1:7892

hosts.txt: one host a line; the pages probed are that host's SERP URLs from <CC>/bundle.jsonl (at most 3 a host).
"""
import argparse, asyncio, base64, gzip, json, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit

MB = re.compile(r"most\s*bet|мост\s*бет|mostbet", re.I)
CTA = re.compile(r"бонус|bonus|регистрац|register|sign ?up|играть|play|перейти|на сайт|забрать|получить|скачать|download|"
                 r"зеркало|войти|login|кіру|тіркел|ставк|apuesta|registr|jugar|descargar|official|официальн", re.I)

LINKS_JS = r"""() => {
  const dec = v => { try { if (/^[A-Za-z0-9+/=]{8,}$/.test(v)) { const s = atob(v); if (/^(https?:|\/)/.test(s)) return s } } catch(e) {} return '' };
  const out = [];
  for (const a of document.querySelectorAll('a[href], [data-href], [data-url], [data-link], [data-go], button[onclick]')) {
    let href = a.getAttribute('href') || '';
    for (const k of ['data-href','data-url','data-link','data-go']) { const v = a.getAttribute(k); if (v) href = dec(v) || v; }
    if (!href || href.startsWith('#') || href.startsWith('javascript') || href.startsWith('mailto') || href.startsWith('tel')) continue;
    let abs; try { abs = new URL(href, location.href).href } catch(e) { continue }
    const img = a.querySelector('img');
    const text = ((a.innerText || '') + ' ' + (a.getAttribute('title') || '') + ' ' + (img ? (img.alt || '') + ' ' + (img.src || '') : '')).replace(/\s+/g, ' ').trim();
    out.push({href: abs, text: text.slice(0, 160)});
  }
  return out;
}"""


def pick(links, page_host):
    """Links worth following: out of the page's own host, or an in-site /go/, /out/, /click redirect; Mostbet-named first."""
    seen, ranked = set(), []
    for l in links:
        h = urlsplit(l["href"]).hostname or ""
        own = h.endswith(page_host) or page_host.endswith(h)
        gate = bool(re.search(r"/(go|out|link|click|redirect|visit|goto|away|ref|bk|bonus)[/_?.-]", l["href"], re.I))
        if own and not gate:
            continue
        if any(s in h for s in ("google.", "facebook.", "t.me", "telegram", "vk.com", "youtube.", "instagram.", "twitter.",
                                 "x.com", "yandex.", "apple.com", "play.google", "wikipedia", "cloudflare")):
            continue
        mb = bool(MB.search(l["text"]) or MB.search(l["href"]))
        cta = bool(CTA.search(l["text"]))
        if not (mb or cta or gate):
            continue
        if l["href"] in seen:
            continue
        seen.add(l["href"])
        ranked.append((0 if mb else 1, l | {"mb": mb}))
    ranked.sort(key=lambda x: x[0])
    return [l for _, l in ranked[:5]]


async def settle(page, wait=25):
    for _ in range(wait):
        t = (await page.title()) or ""
        if not re.search(r"just a moment|один момент|attention required|checking your browser|ddos", t, re.I):
            return t
        await asyncio.sleep(1)
    return await page.title()


TO = [20000]


async def follow(ctx, url, referer):
    p = await ctx.new_page()
    hops = []
    p.on("framenavigated", lambda f: hops.append(f.url) if f == p.main_frame else None)
    try:
        await p.goto(url, referer=referer, wait_until="domcontentloaded", timeout=TO[0])
        await asyncio.sleep(3)
        t = await settle(p, 6)
        return {"final": p.url, "title": t[:120], "hops": [h for h in hops if h != "about:blank"][:8]}
    except Exception as e:
        return {"final": p.url if p.url != "about:blank" else None, "error": str(e)[:120], "hops": hops[:8]}
    finally:
        await p.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slice"); ap.add_argument("cc"); ap.add_argument("hosts")
    ap.add_argument("--proxy", required=True)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--retry-errors", type=int, default=0, help="1: probe again the pages whose line has an error")
    a = ap.parse_args()
    TO[0] = 20000 + 20000 * a.retry_errors
    base = Path(a.slice) / a.cc
    want = [h.strip() for h in open(a.hosts) if h.strip()]
    bundle = {json.loads(l)["host"]: json.loads(l) for l in open(base / "bundle.jsonl")}
    out = base / "probe.jsonl"
    done = {d["url"] for d in map(json.loads, open(out)) if a.retry_errors == 0 or not d.get("error")} if out.exists() else set()
    # --retry-errors: pages that timed out are tried again with longer waits; the later line of a url wins
    (base / "probe").mkdir(exist_ok=True)
    ip = subprocess.run(["curl", "-s", "-m", "15", "-x", a.proxy.replace("socks5://", "socks5h://"), "https://api.ipify.org"],
                        capture_output=True, text=True).stdout.strip()
    print("exit", ip, flush=True)
    u = urlsplit(a.proxy)
    from camoufox.async_api import AsyncCamoufox
    from camoufox import DefaultAddons
    jobs = [(h, s["url"]) for h in want if h in bundle for s in bundle[h]["serp"][:2]]
    n = len(done)
    async with AsyncCamoufox(headless=True, geoip=ip or True, humanize=False, i_know_what_im_doing=True,
                             exclude_addons=[DefaultAddons.UBO],
                             proxy={"server": f"socks5://{u.hostname}:{u.port}"}) as browser:
        q = asyncio.Queue()
        for j in jobs:
            if j[1] not in done:
                q.put_nowait(j)
        cnt = [n]

        async def one(host, url):
            ctx = await browser.new_context()
            page = await ctx.new_page()
            rec = {"host": host, "url": url}
            try:
                r = await page.goto(url, referer="https://www.google.com/", wait_until="domcontentloaded", timeout=30000 + 30000 * a.retry_errors)
                rec["status"] = r.status if r else None
                await asyncio.sleep(4)
                rec["title"] = (await settle(page))[:150]
                rec["final"] = page.url
                for _ in range(3):
                    await page.mouse.wheel(0, 2500); await asyncio.sleep(0.7)
                html = await page.content()
                cnt[0] += 1
                hp = base / "probe" / f"{cnt[0]}.html.gz"
                hp.write_bytes(gzip.compress(html.encode()))
                rec["html"] = str(hp)
                rec["mb_mentions"] = len(MB.findall(re.sub(r"<[^>]+>", " ", html)))
                links = await page.evaluate(LINKS_JS)
                rec["links_total"] = len(links)
                ph = urlsplit(page.url).hostname or host
                rec["followed"] = []
                for l in pick(links, ph.removeprefix("www.")):
                    rec["followed"].append(l | await follow(ctx, l["href"], page.url))
            except Exception as e:
                rec["error"] = str(e)[:200]
            finally:
                await ctx.close()
            with open(out, "a") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fl = rec.get("followed") or []
            print(host, rec.get("status"), (rec.get("title") or rec.get("error") or "")[:50], "|",
                  "; ".join(f"{(x.get('text') or '')[:25]} → {urlsplit(x.get('final') or '').hostname}" for x in fl[:4]), flush=True)



        async def worker():
            while not q.empty():
                host, url = q.get_nowait()
                try:
                    await asyncio.wait_for(one(host, url), 300)
                except Exception as e:
                    print(host, "timeout", e, flush=True)

        await asyncio.gather(*(worker() for _ in range(a.concurrency)))


asyncio.run(main())
