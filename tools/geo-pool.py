#!/usr/bin/env python3
"""Пул выходов по странам для параллельных прогонов: свой mihomo, по порту на сервер Протона.

Основной mihomo Сэма (`proton-sv`) держит `:7891` (фильмы) и `:7892` (GEO — одна страна на всех). Этот пул —
отдельный процесс с отдельной папкой: те же серверы и ключ WireGuard из `~/.config/proton-sv/config.yaml`, но
у каждого сервера свой порт, начиная с 27000, по порядку списка (AD=27000, AE=27001, AE-2=27002 …). Страны не
переключаются, а выбираются портом, поэтому несколько стран идут одновременно и не мешают Geo Browser.

Ключ один на все серверы, и одновременно открытых стран должно быть немного: 17 сразу уронили все
(README mac-vpn, 16.10.2026). Туннель к серверу mihomo открывает при первом запросе, пустой порт ничего не стоит.

  python3 tools/geo-pool.py up            # собрать конфиг и поднять (pid в ~/.config/geo-pool/mihomo.pid)
  python3 tools/geo-pool.py port PL       # → 27xxx
  python3 tools/geo-pool.py check PL KZ   # выход каждого порта по ip-api
  python3 tools/geo-pool.py down
"""
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

SRC = Path.home() / ".config/proton-sv/config.yaml"
DIR = Path.home() / ".config/geo-pool"
BASE = 27000
CTL = "127.0.0.1:26999"


def servers():
    names = []
    for line in SRC.read_text().splitlines():
        m = re.match(r'\s*-\s*\{name:\s*"([A-Z]{2}(?:-2)?)"', line)
        if m:
            names.append(m.group(1))
    return names


def ports():
    return {n: BASE + i for i, n in enumerate(servers())}


def build():
    lines = SRC.read_text().splitlines()
    head, proxies, inside = [], [], False
    for line in lines:
        if line.startswith("proxies:"):
            inside = True
            continue
        if inside:
            if line.startswith("  -") or line.startswith("    "):
                proxies.append(line)
                continue
            inside = False
        if not proxies and not inside:
            if re.match(r"(mixed-port|external-controller|secret|profile|listeners|rules|proxy-groups)\b", line):
                continue
            head.append(line)
    # голова — только настройки до proxies: интерфейс, DNS, логи
    head = [l for l in head if not l.startswith(("  - DOMAIN", "  - MATCH", "  - {name: geo", "  - {name: SEASON", "  - {name: GEO"))]
    out = head + ["proxies:"] + proxies + ["listeners:"]
    for n, p in ports().items():
        out.append(f'  - {{name: "l-{n}", type: mixed, listen: 127.0.0.1, port: {p}, proxy: "{n}"}}')
    out += ["rules:", "  - MATCH,DIRECT", f"external-controller: {CTL}"]
    DIR.mkdir(parents=True, exist_ok=True)
    cfg = DIR / "config.yaml"
    cfg.write_text("\n".join(out) + "\n")
    os.chmod(cfg, 0o600)
    return cfg


def up():
    if (DIR / "mihomo.pid").exists():
        pid = int((DIR / "mihomo.pid").read_text())
        try:
            os.kill(pid, 0)
            print(f"уже работает, pid {pid}")
            return
        except OSError:
            pass
    cfg = build()
    log = open(DIR / "mihomo.log", "a")
    p = subprocess.Popen(["mihomo", "-d", str(DIR), "-f", str(cfg)], stdout=log, stderr=log, start_new_session=True)
    (DIR / "mihomo.pid").write_text(str(p.pid))
    time.sleep(2)
    print(f"pid {p.pid}, портов {len(ports())}, {BASE}…{BASE + len(ports()) - 1}")


def down():
    pid = int((DIR / "mihomo.pid").read_text())
    os.kill(pid, signal.SIGTERM)
    (DIR / "mihomo.pid").unlink()
    print(f"остановлен pid {pid}")


def check(names):
    pm = ports()
    for n in names:
        p = pm[n]
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{p}"}))
        for attempt in range(3):
            try:
                r = opener.open("http://ip-api.com/json/?fields=countryCode,query", timeout=15).read()
                print(n, p, json.loads(r))
                break
            except Exception as e:
                if attempt == 2:
                    print(n, p, "нет ответа:", e)
                time.sleep(2)


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "up":
        up()
    elif cmd == "down":
        down()
    elif cmd == "port":
        print(ports()[args[0].upper()])
    elif cmd == "check":
        check([a.upper() for a in args])
