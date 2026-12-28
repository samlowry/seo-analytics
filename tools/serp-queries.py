#!/usr/bin/env python3
"""Запросы для массового скана выдачи: queries.tsv (cc, query, volume, source).
  python3 tools/serp-queries.py <папка> <dept-serp.csv>
Берёт <папка>/ahrefs/matching-<CC>.json (запросы с Mostbet, спрос от 50) — первые TOP по спросу, без партнёрки,
чужих стран и вопросов; плюс запросы отдела со словом Mostbet; плюс голое «mostbet»; малым гео — шаблоны до MIN."""
import csv, glob, json, os, re, sys
D, DEPT = sys.argv[1:3]
TOP, MIN = 45, 15
MB = re.compile(r'most\s*bet|мост\s*бет', re.I)
DROP = re.compile(r'partner|affiliat|партн[её]р|cash agent|algorithm|delete|account create|problem|номер телефона|black friday|company|\bpredict', re.I)
# страна или её метка в запросе → чужое гео
OWN = {'UZ': r'\buz|узб|\bуз\b', 'KZ': r'\bkz|kazakh|каз(ах)|\bкз\b', 'AZ': r'\baz|azer|azər', 'KG': r'\bkg|кыргыз|\bкг\b|\bкж\b', 'MD': r'\bmd\b|moldova',
       'PK': r'\bpk\b|pakistan', 'BD': r'\bbd|banglad', 'TJ': r'\btj\b|таджик|\bтч\b|\bтҷ\b', 'RU': r'росси', 'AR': r'argentin', 'IN': r'\bindia\b',
       'MA': r'maroc|morocc', 'GH': r'ghana', 'TR': r'turkey|\btr\b', 'NP': r'nepal', 'MY': r'malaysia'}
TPL = ['mostbet casino', 'mostbet login', 'mostbet app', 'mostbet apk', 'mostbet download', 'mostbet registration', 'mostbet bonus',
       'mostbet promo code', 'mostbet online', 'mostbet official website', 'mostbet review', 'mostbet aviator']
RUT = ['мостбет', 'мостбет вход', 'мостбет скачать', 'мостбет зеркало', 'мостбет казино', 'мостбет промокод', 'мостбет регистрация', 'мостбет отзывы']
LOCAL = {'MD': RUT + ['mostbet moldova', 'mostbet inregistrare', 'mostbet cod promotional', 'mostbet pariuri'], 'MY': ['mostbet malaysia'], 'GH': ['mostbet ghana', 'mostbet ghana login'],
         'AR': ['mostbet registro', 'mostbet iniciar sesion', 'mostbet bono de bienvenida', 'mostbet opiniones', 'mostbet descargar'],
         'TJ': ['мостбет вход', 'мостбет зеркало', 'мостбет промокод', 'мостбет регистрация'], 'KG': ['мостбет отзывы']}
norm = lambda q: ' '.join(re.sub(r'[.,\-]', ' ', q.lower()).split())
dept = {}
for r in csv.DictReader(open(DEPT)):
    if MB.search(r['query']): dept.setdefault(r['geo'], []).append(r['query'].strip())
out = []
for f in sorted(glob.glob(f'{D}/ahrefs/matching-*.json')):
    cc = os.path.basename(f)[9:11]; seen = set()
    foreign = re.compile('|'.join(v for k, v in OWN.items() if k != cc), re.I)
    def add(q, vol, src):
        k = norm(q)
        if k in seen or not MB.search(q): return
        seen.add(k); out.append((cc, q, vol, src))
    kws = [k for k in json.load(open(f))['keywords'] if not DROP.search(k['keyword']) and not foreign.search(k['keyword'])]
    add('mostbet', next((k['volume'] for k in kws if k['keyword'] == 'mostbet'), ''), 'ahrefs')
    n = 0
    for k in kws:
        if n >= TOP: break
        b = len(seen); add(k['keyword'], k['volume'], 'ahrefs'); n += len(seen) > b
    for q in dept.get(cc, []): add(q, '', 'dept')
    for q in LOCAL.get(cc, []): add(q, '', 'template')
    if len(seen) < MIN + 10:
        for q in TPL: add(q, '', 'template')
    print(cc, len(seen))
with open(f'{D}/queries.tsv', 'w', newline='') as fh:
    w = csv.writer(fh, delimiter='\t', lineterminator='\n'); w.writerow(['cc', 'query', 'volume', 'source']); w.writerows(out)
print('всего', len(out))
