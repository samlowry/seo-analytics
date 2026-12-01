#!/usr/bin/env python3
"""Беттинг-контроль правила отсева niche-scan: закрывает ли правило «закрытой ниши» общие беттинг-запросы во всех шести странах.
Беттинг здесь — ниша-эталон: в выдаче по нему, по посылке шага 0, места для нового сайта нет. Если правило её не закрывает,
открытым нишам этой страны верить нельзя.

Запросы — общие, без бренда, на языках ниш страны (как в niche-build.py). Выдача — топ-10 Google через XMLRiver,
два снимка, по каждому запросу берётся тот, где первый слабый результат ниже (как в niche-score.py: неполный второй снимок не учитывается). Слабый результат и правило —
те же, что в niche-score.py: код оттуда исполняется как есть. Порядок «головы» — по частотности Ahrefs из data/bet-volumes.json
(нет частотности — порядок списка).

Запуск: python3 tools/niche-bet-control.py [--fetch]   (--fetch снимает недостающую выдачу; без него только считает)
Выход: niche-scan/data/bet-control.jsonl (по запросу), сводка в stdout; домены без DR — в data/dr-batches.json."""
import os, sys, json, re, glob, statistics, importlib.util, argparse, urllib.parse
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = f'{ROOT}/niche-scan/data'
sys.path.insert(0, f'{ROOT}/tools')
def load_serp(run):
    os.environ['NICHE_SERP_RUN'] = run
    spec = importlib.util.spec_from_file_location('serp' + run, f'{ROOT}/tools/niche-serp.py'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
serp, serp2 = load_serp('-bet'), load_serp('-bet2')  # два снимка, как у ниш: results/niche-serp-bet, results/niche-serp-bet2

RU = ['ставки на спорт', 'онлайн казино', 'букмекерская контора', 'лучшие букмекеры', 'приложение для ставок', 'прогнозы на футбол',
      'ставки онлайн', 'казино онлайн на деньги', 'букмекеры', 'ставки на футбол', 'игровые автоматы онлайн', 'авиатор игра']
Q = {
    ('UZ', 'ru'): RU, ('KZ', 'ru'): RU, ('KG', 'ru'): RU, ('MD', 'ru'): RU,
    ('AZ', 'az'): ['idman mərcləri', 'onlayn kazino', 'mərc saytları', 'bukmeker', 'futbol proqnozları', 'mərc tətbiqi',
                   'mərc', 'kazino', 'bukmeker kontorları', 'onlayn mərc', 'aviator oyunu', 'slot oyunları'],
    ('MD', 'ro'): ['pariuri sportive', 'cazino online', 'case de pariuri', 'pariuri online', 'aplicatie pariuri', 'ponturi pariuri',
                   'cazinouri online', 'pariuri fotbal', 'casino online moldova', 'pariuri sportive moldova', 'sloturi online', 'aviator joc'],
    ('PK', 'en'): ['online betting', 'betting sites', 'online casino', 'cricket betting', 'betting app', 'sports betting',
                   'online casino real money', 'cricket betting app', 'best betting sites', 'betting tips', 'aviator game', 'casino games'],
}
ap = argparse.ArgumentParser(); ap.add_argument('--fetch', action='store_true'); a = ap.parse_args()
if a.fetch:
    todo = [(m, cc, q, lang) for m in (serp, serp2) for (cc, lang), qs in Q.items() for q in qs if not os.path.exists(m.path(cc, q, 1))]
    def one(j):
        m, cc, q, lang = j; raw = m.fetch(cc, q, lang, 1)
        if '<error code="999">' not in raw: open(m.path(cc, q, 1), 'w').write(raw)
    with ThreadPoolExecutor(8) as ex: list(ex.map(one, todo))
    print('fetched', len(todo))

# функции и константы оценки — из niche-score.py, как в niche-dr-prep.py
src = open(f'{ROOT}/tools/niche-score.py').read().split('seeds = ')[0]
DR = json.load(open(f'{D}/dr.json'))
VOL = json.load(open(f'{D}/bet-volumes.json')) if os.path.exists(f'{D}/bet-volumes.json') else {}

def run(low_dr):
    g = {'__file__': f'{ROOT}/tools/niche-score.py'}; os.environ['NICHE_LOW_DR'] = str(low_dr); exec(src, g)
    rows, missing = [], set()
    for (cc, lang), qs in Q.items():
        for i, q in enumerate(qs):
            f = serp.path(cc, q, 1)
            if not os.path.exists(f): rows.append(dict(cc=cc, lang=lang, keyword=q, status='error')); continue
            r = serp.parse(open(f).read())
            if 'docs' not in r and not r.get('empty'): rows.append(dict(cc=cc, lang=lang, keyword=q, status='error', error=r.get('error'))); continue
            pos = score(g, low_dr, q, lang, r.get('docs', []), missing); snap = 1
            f2 = serp2.path(cc, q, 1)
            r2 = serp.parse(open(f2).read()) if os.path.exists(f2) else {}
            if 'docs' in r2:
                pos2 = score(g, low_dr, q, lang, r2['docs'], missing)
                b1 = next((x['p'] for x in pos if x['weak']), 99); b2 = next((x['p'] for x in pos2 if x['weak']), 99)
                if b2 > b1 and len(pos2) >= min(8, len(pos)): pos, snap = pos2, 2
            weak = [x for x in pos if x['weak']]
            rows.append(dict(cc=cc, lang=lang, keyword=q, status='ok', volume=VOL.get(f'{cc}|{q}'), order=i, n_top10=len(pos), snap=snap,
                             best_pos=weak[0]['p'] if weak else None, dr_known=sum(x['dr'] is not None for x in pos),
                             top=[f"{x['p']}:{x['host']}:{x['dr']}:{'+'.join(x['weak'])}" for x in pos]))
    return rows, missing

def score(g, low_dr, q, lang, docs, missing):
            pos = []
            for p, d in enumerate(docs[:10]):
                h = g['host'](d['url']); rd = g['regdom'](h); dr = DR.get(rd, DR.get(h))
                if dr is None and not re.fullmatch(r'[\d.]+', h): missing.add(rd)
                why = []
                if g['UGC'].search(h) or g['FORUM'].search(h + urllib.parse.urlsplit(d['url']).path.lower()): why.append('ugc')
                if dr is not None and dr < low_dr: why.append('low_dr')
                if g['mismatch'](q, lang, d['title']) and (dr is None or dr < g['HIGH_DR']): why.append('lang')
                pos.append(dict(p=p + 1, host=h, dr=dr, weak=why))
            return pos

for low in (20, 30):
    rows, missing = run(low)
    print(f'\nDR < {low}:')
    for (cc, lang) in Q:
        k = [r for r in rows if r['cc'] == cc and r['lang'] == lang and r['status'] == 'ok']
        k.sort(key=lambda r: (-(r['volume'] or 0), r['order']))
        heads = k[:3]; noweak_head = sum(1 for r in heads if not r['best_pos']); weak_n = sum(1 for r in k if r['best_pos'])
        culled = noweak_head >= 2 and weak_n < len(k) / 3
        known = sum(r['dr_known'] for r in k); pos = sum(r['n_top10'] for r in k)
        lo = sorted(k, key=lambda r: r['order'])[:3]; nh_lo = sum(1 for r in lo if not r['best_pos'])
        print(f"  {cc} {lang}: слабые у {weak_n}/{len(k)}, головы без слабых {noweak_head}/3 (по порядку списка {nh_lo}/3), DR известен {known}/{pos} -> {'ЗАКРЫТА' if culled else 'НЕ ЗАКРЫТА'}"
              f"  головы: {', '.join(r['keyword'] for r in heads)}")
    if low == 20:
        with open(f'{D}/bet-control.jsonl', 'w') as f:
            for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
        err = [r for r in rows if r['status'] != 'ok']
        if err: print('  ошибки:', [(r['cc'], r['keyword'], r.get('error')) for r in err])
missing = sorted(missing)
json.dump([missing[i:i + 100] for i in range(0, len(missing), 100)], open(f'{D}/dr-batches.json', 'w'))
print('\nдоменов без DR:', len(missing))
