#!/usr/bin/env python3
"""Цепочки от адресов выдачи по странам: <папка>/<CC>/urls.txt → <папка>/<CC>/chain/ через пул geo-pool.
  python3 tools/serp-chain-run.py <папка> [--lanes 1] [--concurrency 6] [--only UZ,KZ]
Страны строго по одной (lanes 1): ключ WireGuard один, на трёх странах сразу обрывалось до 3/4 соединений (замер 29.12.2026).
Выход каждой страны проверяется по ip-api, при ошибке берётся второй сервер. Прерванный прогон продолжается тем же вызовом."""
import argparse, importlib.util, json, queue, subprocess, threading, time, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("geo_pool", HERE / "geo-pool.py")
gp = importlib.util.module_from_spec(_s); _s.loader.exec_module(gp)
UV = ["uv", "run", "-q", "--with", "camoufox[geoip]", "--with", "selectolax<1", "python"]
ap = argparse.ArgumentParser()
ap.add_argument("dir"); ap.add_argument("--lanes", type=int, default=1); ap.add_argument("--concurrency", type=int, default=6)
ap.add_argument("--only", default=""); a = ap.parse_args()
D = Path(a.dir)
only = {x for x in a.only.upper().split(",") if x}

def log(m):
    m = time.strftime("%Y-%m-%d %H:%M:%S ") + m; print(m, flush=True); open(D / "chain-run.log", "a").write(m + "\n")

def country(port):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{port}"}))
    for _ in range(4):
        try: return json.loads(op.open("http://ip-api.com/json/?fields=countryCode,query", timeout=15).read())
        except Exception: time.sleep(3)
    return {}

ports, q = gp.ports(), queue.Queue()
for f in sorted(D.glob("[A-Z][A-Z]/urls.txt"), key=lambda f: -len(open(f).readlines())):
    if not only or f.parent.name in only: q.put(f)

def lane(n):
    while True:
        try: f = q.get_nowait()
        except queue.Empty: return
        cc, port = f.parent.name, None
        for name in (cc, f"{cc}-2"):
            got = country(ports[name]) if name in ports else {}
            if got.get("countryCode") == cc: port = ports[name]; break
        if not port: log(f"[{n}] {cc}: нет выхода из страны, пропуск"); continue
        log(f"[{n}] {cc}: {len(open(f).readlines())} адресов, выход {name} {got['query']}")
        with open(f.parent / "chain.log", "a") as lf:
            rc = subprocess.run(["nice", "-n", "15", *UV, str(HERE / "serp-chain.py"), str(f.parent / "chain"), "--urls", str(f), "--max-nodes", "15",
                                 "--proxy", f"socks5://127.0.0.1:{port}", "--concurrency", str(a.concurrency)], stdout=lf, stderr=subprocess.STDOUT).returncode
        p = f.parent / "chain/clusters.jsonl"; v = {}
        for l in open(p) if p.exists() else []: k = json.loads(l)["verdict"]; v[k] = v.get(k, 0) + 1
        log(f"[{n}] {cc}: код {rc}, {v}")

th = [threading.Thread(target=lane, args=(i,)) for i in range(a.lanes)]
[t.start() for t in th]; [t.join() for t in th]; log("все страны пройдены")
