#!/usr/bin/env python3
"""Съёмка по evidence-plans.jsonl, страны строго по одной.  python3 tools/serp-evidence-run.py <папка> [--concurrency 6] [--only UZ]
Все ролики — в <папка>/evidence (results.jsonl один на срез); снятые ключи пропускаются, код 75 инструмента = запустить снова."""
import argparse, collections, importlib.util, json, subprocess, time, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("geo_pool", HERE / "geo-pool.py"); gp = importlib.util.module_from_spec(_s); _s.loader.exec_module(gp)
UV = ["uv", "run", "-q", "--with", "camoufox[geoip]", "--with", "aiohttp", "--with", "aiohttp-socks", "--with", "selectolax<1", "python"]
ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--concurrency", type=int, default=6); ap.add_argument("--only", default="")
a = ap.parse_args(); D = Path(a.dir); E = D / "evidence"; E.mkdir(exist_ok=True); only = set(filter(None, a.only.split(",")))
SCAN = HERE.parent / "brand-protection/2026-09-28/brand-scan"
def log(m):
    m = time.strftime("%Y-%m-%d %H:%M:%S ") + m; print(m, flush=True); open(E / "run.log", "a").write(m + "\n")
def country(port):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{port}"}))
    for _ in range(4):
        try: return json.loads(op.open("http://ip-api.com/json/?fields=countryCode,query", timeout=15).read())
        except Exception: time.sleep(3)
    return {}
def results(): return {(r := json.loads(l)).get("key") or r["domain"]: r for l in open(E / "results.jsonl")} if (E / "results.jsonl").exists() else {}
by, ports = collections.defaultdict(list), gp.ports()
for p in map(json.loads, open(D / "evidence-plans.jsonl")):
    if not only or p["geo"] in only: by[p["geo"]].append(p["key"])
for cc, keys in sorted(by.items(), key=lambda kv: -len(kv[1])):
    keys = [k for k in keys if k not in results()]
    if not keys: continue
    port = next((ports[n] for n in (cc, f"{cc}-2") if n in ports and country(ports[n]).get("countryCode") == cc), None)
    if not port: log(f"{cc}: нет выхода из страны, пропуск {len(keys)}"); continue
    log(f"{cc}: {len(keys)} роликов"); kf = E / f"keys-{cc}.txt"; kf.write_text("\n".join(keys) + "\n")
    for _ in range(5):
        with open(E / f"run-{cc}.log", "a") as lf:
            rc = subprocess.run(["nice", "-n", "15", *UV, str(HERE / "brand-evidence-video.py"), str(SCAN), str(kf), str(E), "--plans", str(D / "evidence-plans.jsonl"),
                                 "--proxy", f"socks5://127.0.0.1:{port}", "--concurrency", str(a.concurrency)], stdout=lf, stderr=subprocess.STDOUT).returncode
        r = results()
        if rc == 0 or all(k in r for k in keys): break
    log(f"{cc}: код {rc}, снято {sum(k in r for k in keys)}, принято {sum(bool(r[k]['accepted']) for k in keys if k in r)}")
log("все страны сняты")
