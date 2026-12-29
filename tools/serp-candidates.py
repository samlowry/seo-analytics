#!/usr/bin/env python3
"""Кандидаты из выдачи: уникальные адреса топ-10 по гео минус официальное, наше и соцсети/видео/сторы.
Каждому — известен ли домен базе Corsearch (all.csv среза 2026-09-28), нашему скану (classified.csv) и списку на снос.
  python3 tools/serp-candidates.py <папка> <срез 2026-09-28> <срез 2026-11-20> <реестр рефок>
Плюс <CC>/urls.txt для serp-chain-run.py: каждый адрес один раз, в стране с лучшей позицией; с одного сайта (кроме
площадок вроде Behance) — до трёх адресов.
Выход: <папка>/candidates.csv (cc, url, host, best_pos, queries, known_*, excluded)."""
import sys, csv, json, re, collections
from urllib.parse import urlsplit
D, A, B, REG = sys.argv[1:5]
csv.field_size_limit(10**9)
host = lambda u: (urlsplit(u).hostname or '').lower().removeprefix('www.')
def reg(h):
    p = h.split('.')
    return '.'.join(p[-3:]) if len(p) > 2 and len(p[-1]) == 2 and p[-2] in ('com', 'co', 'net', 'org', 'gov', 'edu', 'ac') else '.'.join(p[-2:])
OFFICIAL = re.compile(r'(^|\.)mostbet\.com$')
PLATFORM = re.compile(r'(^|\.)(youtube\.com|youtu\.be|facebook\.com|instagram\.com|tiktok\.com|x\.com|twitter\.com|t\.me|'
                      r'wikipedia\.org|play\.google\.com|apps\.apple\.com|apkpure\.com|uptodown\.com|linkedin\.com|reddit\.com|quora\.com|pinterest\.com)$')
# магазины и каталоги приложений, служебные сайты: кросса там не бывает, открывать незачем
STORE = re.compile(r'(^|\.)(apkpure\.(net|com)|softonic[\w-]*\.\w+|aptoide\.com|malavida\.com|divxland\.org|apkcombo\.com|softportal\.com|microsoft\.com|adobe\.com|'
                   r'google\.\w+|whatsapp\.com|yandex\.\w+|cambridge\.org|pgyer\.com|apkmirror\.com|similarweb\.com|appbrain\.com|ya\.ru|vk\.com|threads\.\w+)$')
UGC = re.compile(r'(behance\.net|medium\.com|blogspot\.com|telegra\.ph|teletype\.in|trustpilot\.com|github\.io|sites\.google\.com|dzen\.ru|issuu\.com|scribd\.com|pages\.dev|vercel\.app|netlify\.app)$')
ours = {l.strip().lower() for l in open(f'{A}/../our-domains.txt') if l.strip() and not l.startswith('#')}
try:
    for e in json.load(open(REG))['entries']:
        for k in ('site', 'domain', 'source_url'):
            v = e.get(k)
            if isinstance(v, str) and v: ours.add(host(v) if '://' in v else v.lower().removeprefix('www.'))
except Exception: pass
base = {(r.get('domain_name') or '').lower().removeprefix('www.') for r in csv.DictReader(open(f'{A}/all.csv'))}
cls = {r['domain']: r['category'] for r in csv.DictReader(open(f'{A}/brand-scan/classified.csv'))}
ts = {r['domain'] for r in csv.DictReader(open(f'{A}/brand-scan/report/takedown-send.csv'))} | {r['domain'] for r in csv.DictReader(open(f'{B}/takedown-send.csv'))}
rows = [json.loads(l) for l in open(f'{D}/serp.jsonl')]
agg = collections.OrderedDict()
for r in rows:
    if 'url' not in r: continue
    k = (r['cc'], r['url'])
    a = agg.setdefault(k, dict(cc=r['cc'], url=r['url'], host=host(r['url']), best_pos=99, queries=set(), snaps=set(), title=r.get('title', '')))
    a['best_pos'] = min(a['best_pos'], r['pos']); a['queries'].add(r['query']); a['snaps'].add(r['snap'])
out = []
for a in agg.values():
    h = a['host']; rh = reg(h)
    ex = 'official' if OFFICIAL.search(h) else 'ours' if (h in ours or rh in ours) else 'platform' if PLATFORM.search(h) else 'store' if STORE.search(h) and not UGC.search(h) else ''
    out.append(dict(cc=a['cc'], url=a['url'], host=h, best_pos=a['best_pos'], n_queries=len(a['queries']), queries=' | '.join(sorted(a['queries']))[:600],
                    snaps=''.join(sorted(a['snaps'])), title=a['title'][:150], excluded=ex,
                    in_corsearch=int(h in base or rh in base), scanned_class=cls.get(h) or cls.get(rh) or '', in_takedown=int(h in ts or rh in ts)))
w = csv.DictWriter(open(f'{D}/candidates.csv', 'w'), fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
for cc in sorted({o['cc'] for o in out}):
    o = [x for x in out if x['cc'] == cc]; k = [x for x in o if not x['excluded']]
    print(f"{cc}: urls {len(o)}, hosts {len({x['host'] for x in o})}; excluded {collections.Counter(x['excluded'] for x in o if x['excluded'])}; "
          f"to check {len(k)} urls / {len({x['host'] for x in k})} hosts; known to Corsearch {len({x['host'] for x in k if x['in_corsearch']})} hosts, in takedown {len({x['host'] for x in k if x['in_takedown']})}")

SITE_LIMIT = 3
import os
best, per, plan = {}, collections.Counter(), collections.defaultdict(list)
for x in out:
    if x['excluded']: continue
    b = best.get(x['url'])
    if not b or (x['best_pos'], -x['n_queries']) < (b['best_pos'], -b['n_queries']): best[x['url']] = x
for x in sorted(best.values(), key=lambda x: (x['best_pos'], -x['n_queries'])):
    if not UGC.search(x['host']) and per[x['host']] >= SITE_LIMIT: continue
    per[x['host']] += 1; plan[x['cc']].append(x['url'])
for cc, us in plan.items():
    os.makedirs(f'{D}/{cc}', exist_ok=True); open(f'{D}/{cc}/urls.txt', 'w').write('\n'.join(us) + '\n')
print('к проверке', {k: len(v) for k, v in plan.items()}, 'всего', sum(map(len, plan.values())), 'из', len(best))
