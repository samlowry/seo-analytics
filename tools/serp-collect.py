#!/usr/bin/env python3
"""Топ-10 Google по запросам из queries.tsv через команду xmlriver (без AI), страна и язык гео строки.
  python3 tools/serp-collect.py <папка>   # читает <папка>/queries.tsv, пишет <папка>/serp/<CC>/<snap>/*.xml и <папка>/serp.jsonl
Уже снятое не запрашивается повторно: сырой ответ лежит в serp/. PK снимается дважды (snap a, b): его выдача нестабильна.
Ответ с ошибкой на диск не пишется — следующий запуск доберёт."""
import sys, os, re, csv, json, hashlib, subprocess, urllib.parse, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
GEO = {'UZ': 'ru', 'KZ': 'ru', 'AZ': 'az', 'KG': 'ru', 'MD': 'ro', 'PK': 'en', 'BD': 'en', 'TJ': 'ru', 'RU': 'ru', 'AR': 'es',
       'IN': 'en', 'MY': 'en', 'MA': 'fr', 'GH': 'en'}
SNAPS = {'PK': ['a', 'b']}
D = sys.argv[1]
qs = list(csv.DictReader(open(f'{D}/queries.tsv'), delimiter='\t'))
jobs = [(r['cc'], r['query'], s) for r in qs for s in SNAPS.get(r['cc'], ['a'])]
def path(cc, q, s):
    os.makedirs(f'{D}/serp/{cc}/{s}', exist_ok=True); return f"{D}/serp/{cc}/{s}/{hashlib.sha1(q.encode()).hexdigest()[:10]}.xml"
def work(j):
    cc, q, s = j
    r = subprocess.run(['xmlriver', 'google', q, '--country', cc, '--lr', GEO[cc], '--raw', '--tries', '6', '--threads', '1'], capture_output=True, text=True)
    if '<doc>' in r.stdout: open(path(*j), 'w').write(r.stdout)
    else: print('ошибка', cc, q, (re.sub(r'<[^>]+>', ' ', r.stdout) + r.stderr).strip()[:140], flush=True)
pend = [j for j in jobs if not os.path.exists(path(*j))]
print(f'jobs {len(jobs)}, to fetch {len(pend)}', flush=True)
with ThreadPoolExecutor(6) as ex: list(ex.map(work, pend))
rows = []
for cc, q, s in jobs:
    if not os.path.exists(path(cc, q, s)): rows.append(dict(cc=cc, query=q, snap=s, error='not fetched')); continue
    raw = open(path(cc, q, s), encoding='utf-8', errors='replace').read()
    try: root = ET.fromstring(raw)
    except ET.ParseError: rows.append(dict(cc=cc, query=q, snap=s, error='parse')); continue
    if root.find('.//error') is not None: rows.append(dict(cc=cc, query=q, snap=s, error=(root.find('.//error').text or '')[:100])); continue
    for i, d in enumerate(root.findall('.//doc')[:10]):
        rows.append(dict(cc=cc, query=q, snap=s, pos=i + 1, url=d.findtext('url'), title=re.sub(r'<[^>]+>', '', d.findtext('title') or ''),
                         snippet=re.sub(r'<[^>]+>', '', (d.findtext('.//passage') or d.findtext('snippet') or ''))[:300]))
with open(f'{D}/serp.jsonl', 'w') as fh:
    for r in rows: fh.write(json.dumps(r, ensure_ascii=False) + '\n')
ok = [r for r in rows if 'url' in r]
for cc in GEO:
    o = [r for r in ok if r['cc'] == cc]
    print(f"{cc}: rows {len(o)}, urls {len({r['url'] for r in o})}, hosts {len({urllib.parse.urlsplit(r['url']).netloc for r in o})}, errors {sum(1 for r in rows if r['cc']==cc and 'error' in r)}")
