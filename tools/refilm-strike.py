#!/usr/bin/env python3
"""Черновик списка на страйк по принятым роликам пересъёмки.
  python3 tools/refilm-strike.py <срез пересъёмки> <срез 2026-09-28>
Берёт принятые ролики без записи hold в review.csv; verdict=url там задаёт адреса вместо домена. Пишет strike-draft.csv (домен или адрес, страна, бренд в конце, ролик)
и strike-draft.txt — английский список для Corsearch. Уровень: статья про Mostbet на чужом сайте (mb_page_other), снятая
со своей страницы, — адрес; остальное — домен. Уже поданные (strike-list.csv) не попадают."""
import csv, json, sys, collections
from pathlib import Path
from urllib.parse import urlsplit
S, A = Path(sys.argv[1]), Path(sys.argv[2])
hold = {r['domain']: r['reason'] for r in csv.DictReader(open(S / 'review.csv')) if r['verdict'] == 'hold'}
pages = {r['domain']: r['urls'].split() for r in csv.DictReader(open(S / 'review.csv')) if r['verdict'] == 'url'}
sent = {r['domain'] for r in csv.DictReader(open(A / 'strike/strike-list.csv'))}
info = {r['domain']: r for r in csv.DictReader(open(A / 'brand-scan/report/takedown-send.csv'))}
rows, seen = [], set()
for f in sorted((S / 'evidence').glob('[A-Z][A-Z]/results.jsonl')):
    for l in open(f):
        r = json.loads(l); d = r['domain']
        if not r['accepted'] or d in hold or d in sent or d in seen: continue
        seen.add(d)
        start = next((a['start'] for a in reversed(r['attempts']) if a['status'] in ('landed', 'shown')), '') or f'https://{d}/'
        page = r['category'] == 'mb_page_other' and urlsplit(start).path not in ('', '/')
        for target in pages.get(d) or [start if page else d]:
          rows.append(dict(target=target, level='url' if page or d in pages else 'domain', domain=d, geo=f.parent.name, category=r['category'],
                           brand_at_end=(r.get('landing') or {}).get('brand') or '', final_url=r.get('final_url') or '',
                           video=f"{f.parent.name}/{r['files'].get('mp4', '')}", note=info.get(d, {}).get('checker_note', '')))
rows = list({x['target']: x for x in rows}.values())
rows.sort(key=lambda x: (x['level'], x['target']))
with open(S / 'strike-draft.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
dom, url = ([x['target'] for x in rows if x['level'] == k] for k in ('domain', 'url'))
t = ['Subject: Mostbet - takedown request', '', 'Hello,', '',
     'Please action the following for trademark infringement (unauthorised use of the Mostbet trademark).', '',
     '1. Domains - take down the whole site', '', *dom, '']
if url: t += ['2. Pages - take down only these pages', '', *url, '']
(S / 'strike-draft.txt').write_text('\n'.join(t + ['Thank you.', '']))
print(f'доменов {len(dom)}, адресов {len(url)}, отложено {len(hold)};', dict(collections.Counter(x['geo'] for x in rows)), dict(collections.Counter(x['category'] for x in rows)))
