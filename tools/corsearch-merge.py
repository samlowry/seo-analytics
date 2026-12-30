#!/usr/bin/env python3
"""Сводит черновики для Corsearch в одно письмо: corsearch-merge.py <выход.txt> <отправленное.txt> <черновик.txt>... [--reviewers <папка>]

--reviewers: обзорники по правилу Сэма от 30.12.2026 — одна или несколько страниц про Mostbet с кроссом → страницы,
массово (verdict.csv, level site) → домен целиком. Страницы берутся из crosses.csv плюс снятая на видео (sites.tsv).
Страница домена, который сносится целиком, отпадает. Совпадение с отправленным письмом — ошибка.
"""
import csv, re, sys
from urllib.parse import urlsplit

HEAD = """Subject: Mostbet - takedown request, 30.12.2026

Hello,

Please action the following for trademark infringement (unauthorised use of the Mostbet trademark).
"""

def parse(path):
    out, sec = {1: set(), 2: set(), 3: set()}, 0
    for line in open(path):
        line = line.strip()
        m = re.match(r"([123])\. ", line)
        if m:
            sec = int(m[1])
        elif sec and line and " " not in line:
            out[sec].add(line)
    return out

def host(u):
    return re.sub(r"^www\.", "", (urlsplit(u).hostname or u).lower())

def reviewers(tot, d):
    ver = {r["site"]: r["level"] for r in csv.DictReader(open(f"{d}/verdict.csv"))}
    pages = {}
    for r in csv.DictReader(open(f"{d}/crosses.csv")):
        pages.setdefault(r["site"], set()).add(r["url"])
    for line in open(f"{d}/sites.tsv"):
        h, u = line.rstrip("\n").split("\t")
        mine = {p for p in tot[2] if host(p) == h or host(p).endswith("." + h)}
        was = "домен" if h in tot[1] else f"{len(mine)} стр."
        tot[1].discard(h)
        if ver[h] == "site":
            tot[2] -= mine
            tot[1].add(h)
        else:
            tot[2] |= pages.get(h, set()) | {u}
        now = "домен" if h in tot[1] else f"{len({p for p in tot[2] if host(p) == h or host(p).endswith('.' + h)})} стр."
        if was != now:
            print(f"  {h}: {was} → {now}")

def main():
    rev = None
    if "--reviewers" in sys.argv:
        i = sys.argv.index("--reviewers"); rev = sys.argv[i + 1]; del sys.argv[i:i + 2]
    dst, sent, *drafts = sys.argv[1:]
    old = parse(sent)
    old = set().union(*old.values())
    tot = {1: set(), 2: set(), 3: set()}
    for d in drafts:
        p = parse(d)
        print(d, {k: len(v) for k, v in p.items()})
        for k in p:
            tot[k] |= p[k]
    if rev:
        reviewers(tot, rev)
    doms = tot[1] | tot[3]
    covered = {u for u in tot[2] if any(host(u) == d or host(u).endswith("." + d) for d in doms)}
    sub = {d for d in doms if any(d.endswith("." + x) for x in doms)}
    print("страницы внутри сносимых доменов:", covered, "| поддомены:", sub, "| в 1 и 3 сразу:", tot[1] & tot[3])
    tot[2] -= covered
    clash = (doms | tot[2]) & old
    if clash or sub or tot[1] & tot[3]:
        sys.exit(f"разобрать руками: {clash or sub or tot[1] & tot[3]}")
    txt = HEAD + "\n1. Domains - take down the whole site\n\n" + "\n".join(sorted(tot[1]))
    txt += ("\n\n2. Pages - take down only these pages\n\nPlease remove the listed pages only, not the host domain.\n\n"
            + "\n".join(sorted(tot[2])))
    if tot[3]:
        txt += "\n\n3. Previously submitted and still live - please action again\n\n" + "\n".join(sorted(tot[3]))
    open(dst, "w").write(txt + "\n\nThank you.\n")
    print("итог", {k: len(v) for k, v in tot.items()}, sum(map(len, tot.values())))

main()
