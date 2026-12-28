#!/usr/bin/env python3
"""Шаг 2 niche-scan: снимки Google через XMLRiver по niche-scan/data/sample.jsonl.
Десктоп, страна ключа, язык интерфейса = язык ключа. Страница 2 — для первых трёх ключей ниши (поле pages).
Сырьё: results/niche-serp/<CC>/<sha>-p<N>.xml (повторный запуск не перекачивает; ошибка 15 «нет результатов» —
это данные, но такие файлы перекачиваются один раз повторно, см. --retry-empty).
Выход: niche-scan/data/serp.jsonl. Запуск: python3 tools/niche-serp.py [--threads 6] [--retry-empty]"""
import os, re, json, time, hashlib, argparse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from xmlriver_cli import google_xml
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Повторный снимок (проверка устойчивости выдачи): NICHE_SERP_RUN=-2 NICHE_SERP_CC=PK,MD — только первая страница,
# сырьё в results/niche-serp-2, выход data/serp-2.jsonl; niche-score берёт из двух снимков более осторожную оценку.
RUN = os.environ.get('NICHE_SERP_RUN', ''); ONLY = set(filter(None, os.environ.get('NICHE_SERP_CC', '').split(',')))
RAW = f'{ROOT}/results/niche-serp{RUN}'
GEO = {'UZ': 2860, 'KZ': 2398, 'AZ': 2031, 'TR': 2792, 'KG': 2417, 'MD': 2498, 'PK': 2586}
def path(cc, q, pg):
    os.makedirs(f'{RAW}/{cc}', exist_ok=True)
    return f"{RAW}/{cc}/{hashlib.sha1(f'{cc}|{q.lower()}'.encode()).hexdigest()[:12]}-p{pg}.xml"
def fetch(cc, q, lang, pg):
    return google_xml(q, GEO[cc], lang, page=pg)
def parse(raw):
    try: root = ET.fromstring(raw.strip())  # XMLRiver иногда отдаёт пробел перед <?xml
    except ET.ParseError as ex: return dict(error=f'xml {ex}')
    err = root.find('.//error')
    if err is not None: return dict(error=f"{err.get('code')} {(err.text or '')[:120]}", empty=err.get('code') == '15')
    return dict(docs=[dict(url=d.findtext('url'), title=re.sub(r'<[^>]+>', '', d.findtext('title') or ''),
                           passage=re.sub(r'<[^>]+>', '', ' '.join(p.text or '' for p in d.findall('.//passage')))[:300]) for d in root.findall('.//doc')])
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--threads', type=int, default=6); ap.add_argument('--retry-empty', action='store_true'); ap.add_argument('--parse-only', action='store_true'); a = ap.parse_args()
    S = [json.loads(l) for l in open(f'{ROOT}/niche-scan/data/sample.jsonl')]
    if ONLY: S = [r for r in S if r['cc'] in ONLY]
    if RUN: S = [dict(r, pages=1) for r in S]
    jobs = [(r['cc'], r['keyword'], r['lang'], pg) for r in S for pg in range(1, r['pages'] + 1)]
    def need(j):
        f = path(j[0], j[1], j[3])
        if not os.path.exists(f) or os.path.getsize(f) == 0: return True  # 0 байт — запрос прерван
        body = open(f, errors='replace').read()
        if 'error code="999"' in body or 'error code="111"' in body: return True  # повторы исчерпаны или нет каналов — переснять
        if a.retry_empty and 'error code="15"' in open(f).read() and not os.path.exists(f + '.first'): os.rename(f, f + '.first'); return True
        return False
    todo = [] if a.parse_only else [j for j in jobs if need(j)]
    print(f'jobs {len(jobs)}, to fetch {len(todo)}', flush=True)
    done = [0]; t0 = time.time()
    def work(j):
        raw = fetch(*j); open(path(j[0], j[1], j[3]), 'w').write(raw); done[0] += 1
        if done[0] % 100 == 0: print(f'  {done[0]}/{len(todo)} {time.time()-t0:.0f}s', flush=True)
    with ThreadPoolExecutor(a.threads) as ex: list(ex.map(work, todo))
    with open(f'{ROOT}/niche-scan/data/serp{RUN}.jsonl', 'w') as out:
        for r in S:
            for pg in range(1, r['pages'] + 1):
                f = path(r['cc'], r['keyword'], pg)
                if not os.path.exists(f) or os.path.getsize(f) == 0: continue  # ещё не снят (режим --parse-only)
                out.write(json.dumps(dict(cc=r['cc'], niche=r['niche'], keyword=r['keyword'], lang=r['lang'], page=pg, **parse(open(f, encoding='utf-8', errors='replace').read())), ensure_ascii=False) + '\n')
    print('done', flush=True)
