#!/usr/bin/env python3
"""Топ-10 Google по запросам из queries.tsv через XMLRiver (без AI), страна и язык гео строки.
  python3 tools/serp-collect.py <папка>      # читает <папка>/queries.tsv, пишет <папка>/serp/<CC>/<snap>/*.xml и <папка>/serp.jsonl
PK снимается дважды (snap a, b): выдача Пакистана в XMLRiver нестабильна между съёмками."""
import sys, os, re, csv, json, time, hashlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENVF = os.environ.get('ENVF', os.path.expanduser('~/Developer/seo-analytics/.env'))
env = {k.strip(): v.split('#')[0].strip() for k, v in (l.split('=', 1) for l in open(ENVF) if '=' in l and not l.startswith('#'))}
GEO = {'KZ': (2398, 'ru'), 'PK': (2586, 'en'), 'AR': (2032, 'es')}
SNAPS = {'PK': ['a', 'b']}
D = sys.argv[1]
qs = list(csv.DictReader(open(f'{D}/queries.tsv'), delimiter='\t'))
jobs = [(r['cc'], r['query'], s) for r in qs for s in SNAPS.get(r['cc'], ['a'])]
def path(cc, q, s):
    os.makedirs(f'{D}/serp/{cc}/{s}', exist_ok=True); return f"{D}/serp/{cc}/{s}/{hashlib.sha1(q.encode()).hexdigest()[:10]}.xml"
def fetch(cc, q, s):
    country, lr = GEO[cc]
    p = dict(user=env['XMLRIVER_USER'], key=env['XMLRIVER_KEY'], query=q, country=country, lr=lr, device='desktop', page=1)
    url = env.get('XMLRIVER_ENDPOINT', 'https://xmlriver.com/search/xml') + '?' + urllib.parse.urlencode(p)
    for i in range(5):
        try:
            with urllib.request.urlopen(url, timeout=120) as f: raw = f.read().decode('utf-8', 'replace')
        except Exception: time.sleep(15 * (i + 1)); continue
        m = re.search(r'<error code="(\d+)"', raw)
        if m and m.group(1) in ('110', '115', '201', '500'): time.sleep(20 if m.group(1) == '500' else 60); continue
        return raw
    return '<yandexsearch><response><error code="999">retries</error></response></yandexsearch>'
def work(j):
    p = path(*j)
    if not os.path.exists(p): open(p, 'w').write(fetch(*j))
pend = [j for j in jobs if not os.path.exists(path(*j))]
print(f'jobs {len(jobs)}, to fetch {len(pend)}', flush=True)
with ThreadPoolExecutor(4) as ex: list(ex.map(work, pend))
rows = []
for cc, q, s in jobs:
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
