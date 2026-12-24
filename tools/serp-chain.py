#!/usr/bin/env python3
"""Follow the Mostbet chain from exact URLs and say what to take down: the whole domain, one page, or every node of a chain.

The site scanner (brand-scan.py) opens https://<domain>/ — right for a domain list, wrong for a SERP, where the hit is one
page: a Behance gallery, an article injected into a hacked site, one rating page of a big portal. This tool starts from the
URL itself, opens it in Camoufox from the geo's exit, and follows links that carry the Mostbet name (in the link, its image,
or the section heading above it) and, on a page about Mostbet alone, its call-to-action and /go/ links. Each landing is
judged by landing_brand.identify(): Mostbet's own frontend ends the branch; another operator's landing ends it as a cross.

Every page on a path that ends in a cross and uses the Mostbet name is a takedown node. Its level:
  url    — the host is a platform (Behance, Medium, Blogspot, ...): "platform"; or the site is about something else, its
           home page neither names Mostbet nor is about gambling by its title: "hacked" when the home has no gambling words
           at all, "media" when it has some (a big portal with a betting section; flagged for a person, a URL at most);
  domain — the home page names Mostbet, or its title or description is about betting: an affiliate or review site.
A page of the start's own site is never a cross; a link named after another brand is a cross-link and is not followed.

  uv run --with 'camoufox[geoip]' --with 'selectolax<1' python tools/serp-chain.py <out-dir> --proxy socks5://127.0.0.1:7892 \
      (--urls urls.txt | --query mostbet --cc AR)

Writes <out-dir>/nodes.jsonl (one line a visited page) and <out-dir>/clusters.json (per start URL: verdict and takedown).
"""
import argparse, asyncio, json, os, re, subprocess, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import landing_brand as lb  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MB = re.compile(r"most\s*bet|мост\s*бет", re.I)
CTA = re.compile(r"бонус|\bbonus|регистрац|\bregist|\bsign ?up\b|играть|\bplay\b|\bjogue\b|\bjogar\b|\bgraj\b|\bhraj\b|"
                 r"перейти|на сайт|забрать|получить|скачать|\bdownload|\bbaixar|\bpobierz|зеркало|войти|\blog ?in\b|кіру|"
                 r"тіркел|сделать ставку|\bapuesta|\baposta|\bjugar\b|\bdescargar|\bofficial|официальн|\bvisit\b|\bclaim\b|"
                 r"\bobtener|\bbet now|\binstalar|\binstall|zagraj|odbierz|aktywuj|wpłać|zarejestr|hrát|získ|registr|stáhn|cadastr|"
                 r"\bapostar|\bganhar|\breclamar|\bspielen|\bjetzt", re.I)
GATE = re.compile(r"/(go|out|link|click|redirect|visit|goto|away|ref|play|reg|register|bonus|promo|bk)(/|\?|$|\.php)", re.I)
BLOCKED = re.compile(r"just a moment|un momento|um momento|chwileczk|okamžik|один момент|attention required|checking your browser|ddos|access denied|403 forbidden", re.I)
SKIP = re.compile(r"(^|\.)(google\.|facebook\.|t\.me|telegram|vk\.com|youtube\.|instagram\.|twitter\.|x\.com|yandex\.|apple\.com|"
                  r"wikipedia|cloudflare|adobe\.com|dmca\.com|uptodown\.com|apps\.apple\.com|tiktok\.|whatsapp|linkedin\.com/share|pinterest\.com/pin/create)", re.I)
PLATFORMS = re.compile(
    r"(^|\.)(behance\.net|medium\.com|blogspot\.com|wordpress\.com|telegra\.ph|teletype\.in|sites\.google\.com|github\.io|"
    r"gitlab\.io|tumblr\.com|notion\.site|wixsite\.com|weebly\.com|webflow\.io|pages\.dev|netlify\.app|vercel\.app|"
    r"glitch\.me|tilda\.ws|ucoz\.\w+|livejournal\.com|dzen\.ru|substack\.com|gitbook\.io|issuu\.com|scribd\.com|"
    r"slideshare\.net|reddit\.com|quora\.com|pinterest\.\w+|linkedin\.com|trustpilot\.com|dribbble\.com|deviantart\.com|"
    r"carrd\.co|strikingly\.com|jimdosite\.com|yolasite\.com|mystrikingly\.com|bitbucket\.io|codepen\.io|hashnode\.dev)$", re.I)
GEO = {"KZ": (2398, "ru"), "PK": (2586, "en"), "AR": (2032, "es"), "CZ": (2203, "cs"), "PL": (2616, "pl"),
       "PT": (2620, "pt"), "MX": (2484, "es"), "IN": (2356, "en"), "DE": (2276, "de")}

LINKS_JS = r"""() => {
  const dec = v => { try { if (/^[A-Za-z0-9+/=]{4,}$/.test(v)) { const s = atob(v); if (/^(https?:|\/)/.test(s)) return s } } catch(e) {} return '' };
  const heads = [...document.querySelectorAll('h2,h3,h4')];
  const headOf = el => { let h = ''; for (const x of heads) { if (x.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING) h = x.innerText; else break } return (h || '').slice(0, 120) };
  const out = [];
  for (const a of document.querySelectorAll('a[href], [data-href], [data-url], [data-link], [data-go], button[onclick]')) {
    let href = a.getAttribute('href') || '';
    for (const k of ['data-href','data-url','data-link','data-go']) { const v = a.getAttribute(k); if (v) href = dec(v) || v; }
    if (!href && a.getAttribute('onclick')) { const m = a.getAttribute('onclick').match(/['"]((https?:)?\/\/[^'"]+|\/[^'"]+)['"]/); if (m) href = m[1] }
    if (!href || href.startsWith('#') || href.startsWith('javascript') || href.startsWith('mailto') || href.startsWith('tel')) continue;
    let abs; try { abs = new URL(href, location.href).href } catch(e) { continue }
    const img = a.querySelector('img');
    const text = ((a.innerText || '') + ' ' + (a.getAttribute('title') || '') + ' ' + (a.getAttribute('aria-label') || '') + ' ' +
                  (img ? (img.alt || '') + ' ' + (img.src || '') : '')).replace(/\s+/g, ' ').trim();
    out.push({href: abs, text: text.slice(0, 160), head: headOf(a)});
  }
  return out;
}"""


def host(u):
    return (urlsplit(u or "").hostname or "").lower().removeprefix("www.")


def same_site(a, b):
    return a == b or a.endswith("." + b) or b.endswith("." + a)


def other_brands(text):
    """Other operators named at least twice in the page text: a review of several brands, not a page about Mostbet."""
    return sorted(n for n, rx in lb.BRAND_RES if len(rx.findall(text)) >= 2)


def pick(links, page_host, mono, fanout):
    """Links to follow, Mostbet-labelled first. Plain cross-links between sites are not followed: only a link named Mostbet,
    or — on a page about Mostbet alone — its calls to action and in-site /go/ redirects. On a platform, the platform's own
    links named Mostbet are followed too (Behance search → galleries)."""
    seen, ranked = set(), []
    for l in links:
        h = host(l["href"])
        if not h or SKIP.search(h) or l["href"] in seen:
            continue
        own = same_site(h, page_host)
        gate = bool(GATE.search(urlsplit(l["href"]).path))
        mb_link = bool(MB.search(l["text"]) or MB.search(l["href"]))
        names_other = any(rx.search(l["text"]) for _, rx in lb.BRAND_RES)  # a link named after another brand is a cross-link
        mb_head = bool(MB.search(l.get("head") or "")) and bool(CTA.search(l["text"]) or gate) and not names_other
        # in-site links are followed only into a page named Mostbet in its path: a gallery on a platform, a post injected
        # into a hacked site, a tag page's articles
        if own and not gate and not (mb_link and MB.search(urlsplit(l["href"]).path)):
            continue
        why = "mb_link" if mb_link and not (names_other and not MB.search(l["text"])) else "mb_section" if mb_head else "cta" if mono and (CTA.search(l["text"]) or gate) else ""
        if not why:
            continue
        seen.add(l["href"])
        ranked.append((({"mb_link": 0, "mb_section": 1, "cta": 2}[why], own and not gate), l | {"edge": why}))  # off-site first
    ranked.sort(key=lambda x: x[0])
    return [l for _, l in ranked[:fanout]]


async def settle(page, wait=20):
    for _ in range(wait):
        t = (await page.title()) or ""
        if not re.search(r"just a moment|один момент|attention required|checking your browser|ddos", t, re.I):
            return t
        await asyncio.sleep(1)
    return await page.title()


async def visit(ctx, url, referer, scroll=True):
    p = await ctx.new_page()
    hops = []
    p.on("framenavigated", lambda f: hops.append(f.url) if f == p.main_frame and f.url != "about:blank" else None)
    try:
        r = await p.goto(url, referer=referer, wait_until="domcontentloaded", timeout=40000)
        await asyncio.sleep(3)
        title = (await settle(p)) or ""
        if scroll:
            for _ in range(3):
                await p.mouse.wheel(0, 2500); await asyncio.sleep(0.5)
        await asyncio.sleep(1.5)
        html = await p.content()
        text = await p.evaluate("() => document.body ? document.body.innerText : ''")
        links = await p.evaluate(LINKS_JS)
        rq, chain = (r.request if r else None), []
        while rq is not None:  # HTTP redirects before the page: framenavigated does not see them
            chain.insert(0, rq.url); rq = rq.redirected_from
        hops = chain + [h for h in hops if h not in chain]
        return {"status": r.status if r else None, "final": p.url, "title": title[:150], "html": html, "text": text,
                "links": links, "hops": list(dict.fromkeys(hops))[:10]}
    except Exception as e:
        return {"error": str(e)[:160], "final": p.url if p.url != "about:blank" else None, "hops": hops[:10]}
    finally:
        await p.close()


def serp_urls(query, cc):
    env = {k.strip(): v.split("#")[0].strip() for k, v in (l.split("=", 1) for l in open(os.environ.get(
        "ENVF", os.path.expanduser("~/Developer/seo-analytics/.env"))) if "=" in l and not l.startswith("#"))}
    country, lr = GEO[cc]
    q = dict(user=env["XMLRIVER_USER"], key=env["XMLRIVER_KEY"], query=query, country=country, lr=lr, device="desktop", page=1)
    raw = urllib.request.urlopen(env.get("XMLRIVER_ENDPOINT", "https://xmlriver.com/search/xml") + "?" +
                                 urllib.parse.urlencode(q), timeout=120).read().decode("utf-8", "replace")
    return raw, [d.findtext("url") for d in ET.fromstring(raw).iter("doc") if d.findtext("url")]


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--proxy", required=True)
    ap.add_argument("--urls"); ap.add_argument("--query"); ap.add_argument("--cc")
    ap.add_argument("--depth", type=int, default=4); ap.add_argument("--fanout", type=int, default=3)
    ap.add_argument("--max-nodes", type=int, default=25, help="pages visited per start URL")
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--ours", default=str(ROOT / "brand-protection/2026-12-24-serp-violators/our-domains.txt"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.query:
        raw, starts = serp_urls(a.query, a.cc)
        (out / "serp.xml").write_text(raw)
    else:
        starts = [l.strip() for l in open(a.urls) if l.strip() and not l.startswith("#")]
    ours = {l.strip().lower().removeprefix("www.") for l in open(a.ours) if l.strip()} if os.path.exists(a.ours) else set()
    ip = subprocess.run(["curl", "-s", "-m", "15", "-x", a.proxy.replace("socks5://", "socks5h://"), "https://api.ipify.org"],
                        capture_output=True, text=True).stdout.strip()
    print("exit", ip, "starts", len(starts), flush=True)
    u = urlsplit(a.proxy)
    from camoufox.async_api import AsyncCamoufox
    from camoufox import DefaultAddons
    homes, nodes_f, clusters = {}, open(out / "nodes.jsonl", "a"), []

    async with AsyncCamoufox(headless=True, geoip=ip or True, humanize=False, i_know_what_im_doing=True,
                             exclude_addons=[DefaultAddons.UBO], proxy={"server": f"socks5://{u.hostname}:{u.port}"}) as browser:

        async def home_of(ctx, h):
            """Home page of a host that uses the mark: is the site built on Mostbet, or does it only carry this page?"""
            if h not in homes:
                r = await visit(ctx, f"https://{h}/", "https://www.google.com/", scroll=False)
                t = (r.get("title") or "") + " " + (r.get("text") or "")
                head = (r.get("title") or "") + " " + " ".join(re.findall(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', r.get("html") or ""))
                homes[h] = {"mb": len(MB.findall(t)) + (5 if MB.search(h) else 0), "gambling": bool(lb.GAMBLING.search(t)),
                            "gambling_title": bool(lb.GAMBLING.search(head) or re.search(r"букмекер|bookmaker|casa de apuestas", head, re.I)),
                            "title": (r.get("title") or "")[:100],
                            "final": r.get("final"), "error": r.get("error")}
            return homes[h]

        async def chain(start, idx):
            ctx = await browser.new_context()
            nodes, seen, by_id = [], set(), {}
            frontier = [(start, "https://www.google.com/", None, {"edge": "serp", "text": "", "head": ""}, 0)]
            try:
                while frontier and len(nodes) < a.max_nodes:
                    url, ref, parent, link, d = frontier.pop(0)
                    if url in seen:
                        continue
                    seen.add(url)
                    r = await visit(ctx, url, ref)
                    fin = r.get("final") or url
                    fh = host(fin)
                    n = {"start": start, "id": len(nodes), "parent": parent, "depth": d, "url": url, "final": fin,
                         "host": fh, "edge": link["edge"], "link_text": link["text"][:80], "head": (link.get("head") or "")[:80],
                         "hops": [host(h) for h in r.get("hops", []) if host(h)], "status": r.get("status"),
                         "title": r.get("title"), "error": r.get("error")}
                    text = (r.get("title") or "") + " " + (r.get("text") or "")
                    n["mb"] = len(MB.findall(text))
                    n["others"] = other_brands(text)
                    ident = lb.identify(fin, r.get("title") or "", r.get("html") or "", r.get("text") or "")
                    n["landing"] = {k: ident[k] for k in ("kind", "brand", "evidence", "pid")}
                    if fh in ours:
                        n["role"] = "ours"
                    elif r.get("error") and not r.get("html"):
                        n["role"] = "error"
                    elif ident["kind"] == "mostbet" and ident["evidence"] == "mostbet_assets":
                        n["role"] = "mostbet"
                    elif BLOCKED.search(r.get("title") or ""):
                        n["role"] = "blocked"
                    elif ident["kind"] == "other_gambling" and n["mb"] == 0 and d > 0 and not same_site(fh, by_id[parent]["host"]):
                        n["role"] = "cross"
                    elif n["mb"] > 0:
                        n["role"] = "mark"
                    else:
                        n["role"] = "neutral"
                    if n["role"] == "mark":
                        mono = len(n["others"]) <= 1
                        n["mono"] = mono
                        if d < a.depth:
                            for l in pick(r.get("links") or [], fh, mono, a.fanout):
                                frontier.append((l["href"], fin, n["id"], l, d + 1))
                    nodes.append(n); by_id[n["id"]] = n
                    print(f"  [{idx}] d{d} {n['role']:7} {fh[:40]:40} {n['landing']['brand'] or ''} {n['edge']}", flush=True)
                # a cross anywhere below a mark node makes every mark node on its path a takedown node
                by = {n["id"]: n for n in nodes}
                hot = set()
                for n in nodes:
                    if n["role"] != "cross":
                        continue
                    p = n["parent"]
                    while p is not None:
                        if by[p]["role"] == "mark":
                            hot.add(p)
                        p = by[p]["parent"]
                take, crosses = [], sorted({n["landing"]["brand"] for n in nodes if n["role"] == "cross"})
                for i in sorted(hot):
                    n = by[i]
                    h = n["host"]
                    if PLATFORMS.search(h):
                        lvl, why = "url", "platform"
                    else:
                        hm = await home_of(ctx, h)
                        if hm["mb"] >= 3 or hm["gambling_title"]:
                            lvl, why = "domain", "site"  # the site itself is an affiliate or review of gambling
                        else:
                            lvl, why = "url", "media" if hm["gambling"] else "hacked"
                    take.append({"target": h if lvl == "domain" else n["url"], "level": lvl, "why": why, "node": i})
                    for rh in dict.fromkeys([host(n["url"])] + n["hops"]):  # a domain named Mostbet that only redirects into this page is part of the chain
                        if rh != h and MB.search(rh) and rh not in ours and not same_site(rh, h):
                            take.append({"target": rh, "level": "domain", "why": "redirect", "node": i})
                # the TDS and redirect hosts between a hot node and the cross: listed, not taken down (no mark)
                tds = sorted({h for n in nodes if n["role"] == "cross" for h in n["hops"]} - {n["host"] for n in nodes})
                verdict = "cross" if hot else "mostbet" if any(n["role"] == "mostbet" for n in nodes) else \
                          "error" if all(n["role"] == "error" for n in nodes[:1]) else "none"
                c = {"start": start, "verdict": verdict, "crosses": crosses, "takedown": take, "tds": tds,
                     "visited": len(nodes)}
                clusters.append(c)
                for n in nodes:
                    nodes_f.write(json.dumps(n, ensure_ascii=False) + "\n")
                nodes_f.flush()
                print(f"[{idx}] {verdict:7} {start[:70]} → " + ", ".join(f"{t['level']}:{t['target'][:50]}({t['why']})" for t in take),
                      flush=True)
            finally:
                await ctx.close()

        q = list(enumerate(starts))

        async def worker():
            while q:
                i, s = q.pop(0)
                try:
                    await asyncio.wait_for(chain(s, i), 900)
                except Exception as e:
                    print(f"[{i}] fail {s} {e}", flush=True)
                    clusters.append({"start": s, "verdict": "error", "error": str(e)[:160], "takedown": []})

        await asyncio.gather(*(worker() for _ in range(a.concurrency)))

    order = {s: i for i, s in enumerate(starts)}
    clusters.sort(key=lambda c: order.get(c["start"], 0))
    # one takedown list over all starts: a domain absorbs the pages on it
    doms = {t["target"] for c in clusters for t in c["takedown"] if t["level"] == "domain"}
    merged = {}
    for c in clusters:
        for t in c["takedown"]:
            if t["level"] == "url" and host(t["target"]) in doms:
                continue
            merged.setdefault(t["target"], t | {"starts": []})["starts"].append(c["start"])
    (out / "clusters.json").write_text(json.dumps({"exit": ip, "clusters": clusters, "takedown": list(merged.values()),
                                                   "homes": homes}, ensure_ascii=False, indent=1))
    print("takedown:", *(f"{t['level']:6} {t['why']:8} {t['target']}" for t in merged.values()), sep="\n  ")


asyncio.run(main())
