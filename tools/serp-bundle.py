#!/usr/bin/env python3
"""Досье по каждому хосту выдачи для проверки агентами: класс сканера, запросы и позиции, адреса в выдаче,
куда ведут ссылки (главная и страницы из выдачи), путь к сохранённому HTML.
  python3 tools/serp-bundle.py <папка> <CC>   → <папка>/<CC>/bundle.jsonl"""
import sys, csv, json, gzip, os, collections
D, cc = sys.argv[1], sys.argv[2]
R = f'{D}/{cc}'
csv.field_size_limit(10**9)
cand = [r for r in csv.DictReader(open(f'{D}/candidates.csv')) if r['cc'] == cc and not r['excluded']]
cls = {r['domain']: r for r in csv.DictReader(open(f'{R}/brand-scan/classified.csv'))} if os.path.exists(f'{R}/brand-scan/classified.csv') else {}
dest = collections.defaultdict(list)
if os.path.exists(f'{R}/brand-scan/destinations.csv'):
    for r in csv.DictReader(open(f'{R}/brand-scan/destinations.csv')):
        dest[r['domain']].append({k: r.get(k, '')[:160] for k in ('via', 'url', 'final_url', 'kind', 'brand', 'pid')})
mb = collections.defaultdict(list)
p = f'{R}/brand-scan/mbpages-scan.jsonl.gz'
if os.path.exists(p):
    for l in gzip.open(p, 'rt'):
        d = json.loads(l)
        for x in d.get('destinations', [])[:30]:
            mb[d['domain']].append({k: str(x.get(k, ''))[:160] for k in ('via', 'url', 'final_url', 'kind', 'brand')})
hosts = collections.OrderedDict()
for r in cand:
    h = hosts.setdefault(r['host'], dict(host=r['host'], serp=[], in_corsearch=r['in_corsearch'], in_takedown=r['in_takedown'], sept_class=r['scanned_class']))
    h['serp'].append(dict(url=r['url'], best_pos=int(r['best_pos']), queries=r['queries'], title=r['title']))
html = f'{R}/brand-scan/html'
with open(f'{R}/bundle.jsonl', 'w') as f:
    for h, b in hosts.items():
        c = cls.get(h, {})
        b.update(category=c.get('category', 'not_classified'), tags=c.get('tags', ''), why=c.get('why', '')[:300],
                 home_destinations=dest.get(h, [])[:25], page_destinations=mb.get(h, [])[:25],
                 html=[os.path.abspath(f'{html}/{x}') for x in sorted(os.listdir(html)) if x.startswith(h + '.')] if os.path.isdir(html) else [])
        f.write(json.dumps(b, ensure_ascii=False) + '\n')
print(cc, len(hosts), 'hosts', collections.Counter(cls.get(h, {}).get('category', 'not_classified') for h in hosts).most_common())
