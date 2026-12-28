#!/usr/bin/env python3
"""Что Google держит в индексе по странице: site:/inurl: с +"mostbet" через XMLRiver, из страны гео.
Нужно для спорных находок: на странице сейчас Mostbet нет, а в выдаче она стоит по запросу Mostbet.
  python3 tools/serp-index-check.py <out_dir> CC 'запрос' ['запрос' …]   → <out_dir>/<sha>.xml, печать выдачи"""
import sys, os, re, hashlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET
ENVF = os.environ.get('ENVF', os.path.expanduser('~/Developer/seo-analytics/.env'))
env = {k.strip(): v.split('#')[0].strip() for k, v in (l.split('=', 1) for l in open(ENVF) if '=' in l and not l.startswith('#'))}
GEO = {'KZ': (2398, 'ru'), 'PK': (2586, 'en'), 'AR': (2032, 'es')}
out, cc, qs = sys.argv[1], sys.argv[2], sys.argv[3:]
for q in qs:
    p = f"{out}/{cc}-{hashlib.sha1(q.encode()).hexdigest()[:10]}.xml"
    if not os.path.exists(p):
        country, lr = GEO[cc]
        u = env.get('XMLRIVER_ENDPOINT', 'https://xmlriver.com/search/xml') + '?' + urllib.parse.urlencode(
            dict(user=env['XMLRIVER_USER'], key=env['XMLRIVER_KEY'], query=q, country=country, lr=lr, device='desktop', page=1))
        open(p, 'w').write(urllib.request.urlopen(u, timeout=120).read().decode('utf-8', 'replace'))
    raw = open(p).read()
    root = ET.fromstring(raw); err = root.find('.//error')
    docs = root.findall('.//doc')
    print(f"\n### [{cc}] {q} → {len(docs)} результатов" + (f" | error: {err.text}" if err is not None else ''))
    for i, d in enumerate(docs[:10]):
        t = re.sub(r'<[^>]+>', '', d.findtext('title') or ''); s = re.sub(r'<[^>]+>', '', d.findtext('.//passage') or '')
        print(f"  {i+1}. {d.findtext('url')}\n     {t[:100]}\n     {s[:220]}")
