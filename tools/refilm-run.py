#!/usr/bin/env python3
"""Пересъёмка доказательств по странам: очередь `queue.csv` → ролики из страны сайта через пул geo-pool.

Задача — пара (группа, страна). Группы идут по порядку: landed_mostbet (клик из Сербии привёл на Mostbet — главные
подозреваемые на подмену по стране), failed, never_filmed. Внутри группы — страны по убыванию числа сайтов.
Дорожки (`--lanes`) берут задачи из общей очереди; у каждой задачи свой порт пула, поэтому страны идут параллельно.
Перед задачей выход проверяется по ip-api: страна не та — пробуется второй сервер (`PL-2`), потом задача
откладывается с пометкой в журнале. Сайты без DNS и без страны (`geo=?`) сюда не попадают.

Ролики — `<out>/<CC>/` (results.jsonl, actions.log, <класс>/<домен>.mp4|png, rejected/). Прерванный прогон
продолжается тем же вызовом: снятые сайты инструмент пропускает.

  python3 tools/refilm-run.py <scan_dir> brand-protection/2026-12-28-refilm/queue.csv brand-protection/2026-12-28-refilm/evidence \
      --lanes 2 --concurrency 2 [--groups landed_mostbet] [--only PL,CZ]
"""
import argparse
import collections
import csv
import json
import queue
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import importlib.util
_s = importlib.util.spec_from_file_location("geo_pool", HERE / "geo-pool.py")
gp = importlib.util.module_from_spec(_s)
_s.loader.exec_module(gp)

PROTON = {"GB": "UK"}  # у Протона Великобритания зовётся UK, ip-api отвечает GB
GROUPS = ["landed_mostbet", "failed", "never_filmed"]
UV = ["uv", "run", "-q", "--with", "camoufox[geoip]", "--with", "aiohttp", "--with", "aiohttp-socks",
      "--with", "selectolax<1", "python"]


def exit_country(port):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{port}"}))
    for _ in range(4):
        try:
            return json.loads(op.open("http://ip-api.com/json/?fields=countryCode,query", timeout=15).read())
        except Exception:
            time.sleep(3)
    return {}


def log(msg, path):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True)
    with open(path, "a") as f:
        f.write(line + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scan_dir")
    ap.add_argument("queue_csv")
    ap.add_argument("out")
    ap.add_argument("--lanes", type=int, default=2)
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--groups", default=",".join(GROUPS))
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    jlog = out / "run.log"
    only = {x.strip().upper() for x in a.only.split(",") if x.strip()}
    rows = [r for r in csv.DictReader(open(a.queue_csv)) if r["resolves"] == "True" and r["geo"] != "?"
            and (not only or r["geo"] in only)]
    ports = gp.ports()
    tasks = queue.Queue()
    for g in [x for x in GROUPS if x in a.groups.split(",")]:
        by = collections.defaultdict(list)
        for r in rows:
            if r["group"] == g:
                by[r["geo"]].append(r["domain"])
        for cc, doms in sorted(by.items(), key=lambda kv: -len(kv[1])):
            if PROTON.get(cc, cc) not in ports:
                log(f"нет сервера Протона для {cc}, пропуск {len(doms)} сайтов", jlog)
                continue
            tasks.put((g, cc, doms))
    log(f"задач {tasks.qsize()}, сайтов {len(rows)}, дорожек {a.lanes}", jlog)
    busy = set()
    busy_lock = threading.Lock()

    def lane(n):
        while True:
            try:
                g, cc, doms = tasks.get_nowait()
            except queue.Empty:
                return
            with busy_lock:
                if cc in busy:  # одна страна — одна дорожка: инструмент пишет в одну папку
                    tasks.put((g, cc, doms))
                    time.sleep(5)
                    continue
                busy.add(cc)
            try:
                port = None
                pn = PROTON.get(cc, cc)
                for name in (pn, f"{pn}-2"):
                    if name not in ports:
                        continue
                    got = exit_country(ports[name])
                    if got.get("countryCode") == cc:
                        port = ports[name]
                        log(f"[{n}] {g} {cc}: {len(doms)} сайтов, выход {name} {got.get('query')}", jlog)
                        break
                    log(f"[{n}] {cc}: сервер {name} вышел из {got or 'никуда'}", jlog)
                if not port:
                    log(f"[{n}] {g} {cc}: нет выхода из страны, отложено", jlog)
                    continue
                d = out / cc
                d.mkdir(exist_ok=True)
                keys = d / f"keys-{g}.txt"
                keys.write_text("\n".join(doms) + "\n")
                cmd = ["nice", "-n", "15", *UV, str(HERE / "brand-evidence-video.py"), a.scan_dir, str(keys), str(d),
                       "--proxy", f"socks5://127.0.0.1:{port}", "--concurrency", str(a.concurrency)]
                with open(d / f"run-{g}.log", "a") as lf:
                    rc = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT).returncode
                ok = rej = 0
                if (d / "results.jsonl").exists():
                    for x in open(d / "results.jsonl"):
                        j = json.loads(x)
                        if j["domain"] in doms:
                            ok += bool(j.get("accepted"))
                            rej += not j.get("accepted")
                log(f"[{n}] {g} {cc}: готово, код {rc}, принято {ok}, отказ {rej}", jlog)
            finally:
                with busy_lock:
                    busy.discard(cc)

    th = [threading.Thread(target=lane, args=(i,)) for i in range(a.lanes)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    log("все задачи пройдены", jlog)


if __name__ == "__main__":
    main()
