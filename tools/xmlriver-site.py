#!/usr/bin/env python3
"""Задача 2: обычная выдача Google через XMLRiver (без AI) с оператором site:<tld>, страницы 1–10.
Выход: results/ai/site/<CC>/<sha>-p<N>.xml и results/ai/site/results.jsonl (url, title, snippet, query, page, pos)."""
import sys, os, re, json, hashlib, urllib.parse, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from xmlriver_cli import google_xml
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f'{ROOT}/results/ai/site'
COUNTRY = {'KZ': 2398, 'AZ': 2031, 'UZ': 2860}
TLD = {'KZ': 'kz', 'AZ': 'az', 'UZ': 'uz'}
QUERIES = ['mostbet', 'мостбет', 'mostbet отзывы', 'мостбет отзывы', 'букмекерские конторы', 'лучшие букмекерские конторы']
PAGES = int(sys.argv[1]) if len(sys.argv) > 1 else 10
def fetch(cc, q, page):
    return google_xml(f'{q} site:{TLD[cc]}', COUNTRY[cc], 'ru', page=page)
jobs = [(cc, q, pg) for cc in COUNTRY for q in QUERIES for pg in range(1, PAGES + 1)]
def path(cc, q, pg):
    os.makedirs(f'{OUT}/{cc}', exist_ok=True); return f"{OUT}/{cc}/{hashlib.sha1(q.encode()).hexdigest()[:10]}-p{pg}.xml"
pending = [j for j in jobs if not os.path.exists(path(*j))]
print(f'jobs {len(jobs)}, to fetch {len(pending)}', flush=True)
def work(j): open(path(*j), 'w').write(fetch(*j)); return j
done = 0
with ThreadPoolExecutor(3) as ex:
    for fut in as_completed([ex.submit(work, j) for j in pending]):
        done += 1
        if done % 20 == 0 or done == len(pending): print(f'  {done}/{len(pending)}', flush=True)
rows = []
for cc, q, pg in jobs:
    raw = open(path(cc, q, pg), encoding='utf-8', errors='replace').read()
    try: root = ET.fromstring(raw)
    except ET.ParseError: continue
    if root.find('.//error') is not None: rows.append(dict(cc=cc, query=q, page=pg, error=(root.find('.//error').text or '')[:100])); continue
    for i, d in enumerate(root.findall('.//doc')):
        rows.append(dict(cc=cc, query=q, page=pg, pos=(pg - 1) * 10 + i + 1, url=d.findtext('url'), title=re.sub(r'<[^>]+>', '', d.findtext('title') or ''),
                         snippet=re.sub(r'<[^>]+>', '', (d.findtext('.//passage') or d.findtext('snippet') or ''))[:300]))
with open(f'{OUT}/results.jsonl', 'w') as fh:
    for r in rows: fh.write(json.dumps(r, ensure_ascii=False) + '\n')
ok = [r for r in rows if 'url' in r]; errs = [r for r in rows if 'error' in r]
print(f'rows {len(ok)}, errors {len(errs)}, unique urls {len({r["url"] for r in ok})}, unique hosts {len({urllib.parse.urlsplit(r["url"]).netloc for r in ok})}')
for cc in COUNTRY: print(f"  {cc}: {len({r['url'] for r in ok if r['cc'] == cc})} urls, {len({urllib.parse.urlsplit(r['url']).netloc for r in ok if r['cc'] == cc})} hosts")
