#!/usr/bin/env python3
"""Шаг 3 niche-scan: оценка ниш по снимкам выдачи.
Вход: niche-scan/seeds.json, data/keywords.jsonl, data/sample.jsonl, data/serp.jsonl, data/dr.json (домен → DR Ahrefs).
Выход: niche-scan/data/keys-scored.jsonl (по ключу), niche-scan/data/niches.csv (по нише × стране).

Слабый результат в топ-10 — любое из:
  ugc     форум, вопросы-ответы, блог-платформа (список UGC ниже); соцсети не считаются — там официальные аккаунты;
  low_dr  DR домена < LOW_DR по Ahrefs (домены без DR не считаются слабыми по этому признаку) И органический трафик домена
          (Ahrefs org_traffic, весь домен, все страны — data/traffic.json) < LOW_TRAFFIC; трафик не известен — хватает DR.
          По умолчанию трафик выключен (NICHE_LOW_TRAFFIC=inf). Гипотеза Сэма: у партнёрских сайтов букмекеров с DR 0–18 DR занижен,
          потому что сетка доноров закрыта от AhrefsBot (ссылки не мерились). Проверка 2.12.2026 — раздел «Порог трафика» в 01-niches.md:
          беттинг-контроль трафик почти не закрывает, а оценки ниш режет в 3–6 раз — у слабого сайта ниши трафик идёт с той же ниши;
  lang    страница не на языке запроса: локальный запрос (uz/az с местными буквами) — заголовок кириллицей;
          русский запрос — заголовок без кириллицы; не считается у доменов с DR >= HIGH_DR (Google Translate, Википедия).
Тонкие и старые страницы не мерились.
Брендовые запросы МФО, банков и лотерей (BRAND) выброшены из ниш: по бренду выдачу держит владелец.
Целевая позиция ключа — лучшая позиция слабого результата в топ-10. Визиты = частотность × min(cps, 1) × доля кликов позиции.
cps (clicks per search, Ahrefs) учитывает поиски без клика; если его нет — cps ниши в стране, взвешенный по частотности, иначе тот же по всем странам, иначе 0,8.
Закрытый ключ: в топ-20 не больше CLOSED_N результатов (для ключей со снятой второй страницей) и слабых в топ-10 нет.
Закрытая ниша («как в беттинге»): у 2 и больше из 3 самых частотных ключей выборки в топ-10 нет слабых результатов
И слабые результаты есть меньше чем у трети ключей выборки (ниша закрыта целиком, а не только в головах).
Контроль — tools/niche-bet-control.py (общие беттинг-запросы, 12 на страну и язык, два снимка 1.12.2026): правило закрывает беттинг
в UZ, KZ и MD (ro); в KG, AZ, PK и MD (ru) не закрывает — в топе беттинга там сайты с DR < 20 (рейтинги, партнёрки, kg.tennisi.com), reddit, quora.
Обрезанность выдачи (closed_head) — отдельный признак, в отбраковку не входит: на контроле шага 0 (общие беттинг-запросы)
она закрывала 1–2 запроса из 6 в стране, а «нет слабых» — большинство.
Оценка ниши = визиты выборки × (частотность ниши / частотность выборки) — экстраполяция на неснятые ключи."""
import json, re, os, csv, statistics, collections, itertools, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = f'{ROOT}/niche-scan/data'
LOW_DR, HIGH_DR, CLOSED_N = int(os.environ.get("NICHE_LOW_DR", 30)), 70, 12
SHARE = [0.39, 0.18, 0.11, 0.08, 0.06, 0.05, 0.04, 0.035, 0.03, 0.025]
# Соцсети (instagram, facebook, x, tiktok, t.me, vk, ok) сюда не входят: в головных запросах там официальные аккаунты сущности.
UGC = re.compile(r'(^|\.)(reddit\.com|quora\.com|pinterest\.[a-z.]+|'
                 r'otvet\.mail\.ru|answers\.mail\.ru|blogspot\.com|wordpress\.com|livejournal\.com|pikabu\.ru|dzen\.ru|sites\.google\.com|medium\.com|tgstat\.[a-z]+|'
                 r'znanija\.com|brainly\.[a-z.]+|eksisozluk\.com|uludagsozluk\.com|onedio\.com|teletype\.in|vc\.ru|habr\.com|tumblr\.com|fandom\.com|ask\.fm|'
                 r'threads\.net|linkedin\.com|wattpad\.com|ficbook\.net|scribd\.com|studfile\.net|studopedia\.[a-z]+|myshared\.ru|infourok\.ru|nsportal\.ru|multiurok\.ru|my1\.ru|ucoz\.[a-z]+|narod\.ru)$')  # my1.ru, ucoz, narod — бесплатный хостинг uCoz
# /topic без номера — рубрики СМИ (gulfnews.com/topic/psl), не форум; форумная тема — /topic/123, showtopic, viewtopic
FORUM = re.compile(r'(^forum\.|\.forum\.|/forum|/threads?/|/topic[/-]\d|showtopic|/questions?/|/viewtopic)')
OWNER = re.compile(r'(\.gov\.[a-z]{2}$|^gov\.[a-z]{2}$|\.gov$|egov\.kz$|e-gov\.az$|turkiye\.gov\.tr$|play\.google\.com$|apps\.apple\.com$|\.edu\.[a-z]{2}$|\.k12\.tr$|\.bel\.tr$|\.mil\.)')
SUF2 = {'com.tr', 'gov.tr', 'org.tr', 'net.tr', 'edu.tr', 'k12.tr', 'gen.tr', 'bel.tr', 'av.tr', 'gov.uz', 'co.uz', 'com.uz', 'org.uz', 'edu.uz', 'gov.kz', 'com.kz', 'edu.kz', 'org.kz',
        'gov.az', 'com.az', 'edu.az', 'org.az', 'net.az', 'gov.kg', 'com.kg', 'org.kg', 'edu.kg', 'co.uk', 'com.ua', 'org.ua', 'com.ru', 'msk.ru', 'spb.ru', 'com.br', 'co.in', 'com.au', 'org.ru', 'com.ng', 'gov.in', 'com.pk', 'gov.pk', 'edu.pk', 'org.pk', 'net.pk', 'web.pk', 'gov.md', 'org.md', 'com.md',
        'co.zw', 'com.ai', 'com.am', 'com.bd', 'com.in', 'com.pa', 'com.ro', 'com.sa', 'com.sg'}  # без них betus.com.pa сводился к com.pa
def host(u): return urllib.parse.urlsplit(u).netloc.lower().split(':')[0].removeprefix('www.')
SLD = re.compile(r'(com|co|org|net|gov|edu|ac|or|ne|go|gob|biz|info|nic)\.[a-z]{2}')  # зоны второго уровня вида com.co, org.uk, ac.pk
def regdom(h):
    p = h.split('.')
    return '.'.join(p[-3:]) if len(p) >= 3 and ('.'.join(p[-2:]) in SUF2 or SLD.fullmatch('.'.join(p[-2:]))) else '.'.join(p[-2:])
def cyr(s): return len(re.findall('[а-яё]', s.lower()))
def lat(s): return len(re.findall('[a-z]', s.lower()))
LOCAL = {'uz': re.compile(r"[ʻ'‘’]|\b(va|uchun|bilan|qanday|yangi|kun|yil|haqida|olish|narxi|bugun|ertangi|sinf|ish|qo|o'z|ozbek|o'zbek|tilida|kino|ob-havo|namoz|vaqti)\b|sh|ch|q"),
         'az': re.compile(r'[əğışçöü]|\b(və|üçün|ilə|necə|yeni|gün|il|haqqında|qiyməti|bu gün|sabah|sinif)\b'), 'tr': re.compile(r'.'), 'ru': re.compile(r'[а-яё]')}
def mismatch(q, qlang, title):
    if not title or title.startswith('http') or '/' in title.split()[0]: return False  # вместо заголовка URL — язык не определить
    if qlang == 'ru': return cyr(q) > 0 and cyr(title) == 0 and lat(title) > 5
    if qlang in ('uz', 'az') and LOCAL[qlang].search(q.lower()) and cyr(q) == 0: return cyr(title) > lat(title)
    if qlang == 'ro': return cyr(q) == 0 and cyr(title) > lat(title)  # румынский запрос — заголовок кириллицей
    # en (PK): не проверяется — страница на урду для пакистанского англоязычного запроса не считается чужой
    return False
from niche_brand import BRAND, NAV, brand  # noqa: E402
LOW_TRAFFIC = float(os.environ.get('NICHE_LOW_TRAFFIC', 'inf'))
TRAFFIC = json.load(open(f'{D}/traffic.json')) if os.path.exists(f'{D}/traffic.json') else {}
def low_dr(h, rd, dr):
    if dr is None or dr >= LOW_DR: return False
    t = TRAFFIC.get(rd, TRAFFIC.get(h))
    return t is None or t < LOW_TRAFFIC
seeds = {n['id']: n for n in json.load(open(f'{ROOT}/niche-scan/seeds.json'))['niches']}
DR = json.load(open(f'{D}/dr.json')) if os.path.exists(f'{D}/dr.json') else {}
KW_ALL = [json.loads(l) for l in open(f'{D}/keywords.jsonl')]
KW = [r for r in KW_ALL if not brand(r)]
SAMPLE = [s for s in (json.loads(l) for l in open(f'{D}/sample.jsonl')) if not brand(s)]
SERP = collections.defaultdict(dict)
for l in open(f'{D}/serp.jsonl'):
    r = json.loads(l); SERP[(r['cc'], r['keyword'])][r['page']] = r
# Второй снимок первой страницы (27.11, все страны: топ-10 двух снимков совпадает лишь на 36–41 % доменов): из двух берётся тот,
# где первый слабый результат ниже (меньше визитов) — осторожная оценка. Второй снимок короче первого (меньше min(8, длина первого)
# результатов) не учитывается: недогруженная выдача иначе читалась бы как «слабых нет».
SERP2 = {}
if os.path.exists(f'{D}/serp-2.jsonl'):
    for l in open(f'{D}/serp-2.jsonl'):
        r = json.loads(l)
        if 'docs' in r: SERP2[(r['cc'], r['keyword'])] = r['docs']
def wcps(rs):
    v = [(r['cps'], r['volume']) for r in rs if r['cps'] is not None]
    return sum(c * w for c, w in v) / sum(w for _, w in v) if v else None
cps_niche = {nid: wcps(list(g)) for nid, g in itertools.groupby(sorted(KW, key=lambda r: r['niche']), key=lambda r: r['niche'])}
cps_med = {}
for (cc, nid), g in itertools.groupby(sorted(KW, key=lambda r: (r['cc'], r['niche'])), key=lambda r: (r['cc'], r['niche'])):
    c = wcps(list(g)); cps_med[(cc, nid)] = c if c is not None else cps_niche.get(nid) or 0.8
keys = []
for s in SAMPLE:
    pp = SERP.get((s['cc'], s['keyword']), {}); p1 = pp.get(1, {})
    if 'docs' not in p1 and not p1.get('empty'): keys.append(dict(s, status='error')); continue
    def score_docs(docs):
        pos = []
        for i, d in enumerate(docs):
            h = host(d['url']); rd = regdom(h); dr = DR.get(rd, DR.get(h))
            why = []
            if UGC.search(h) or FORUM.search(h + urllib.parse.urlsplit(d['url']).path.lower()): why.append('ugc')
            if low_dr(h, rd, dr): why.append('low_dr')
            if mismatch(s['keyword'], s['lang'], d['title']) and (dr is None or dr < HIGH_DR): why.append('lang')
            pos.append(dict(p=i + 1, host=h, dom=rd, dr=dr, owner=bool(OWNER.search(h)), weak=why))
        return pos
    docs = p1.get('docs', [])[:10]
    n20 = len(docs) + len(pp.get(2, {}).get('docs', [])) if s['pages'] == 2 else None
    pos = score_docs(docs); snap = 1
    if (s['cc'], s['keyword']) in SERP2:
        pos2 = score_docs(SERP2[(s['cc'], s['keyword'])][:10])
        b1 = next((x['p'] for x in pos if x['weak']), 99); b2 = next((x['p'] for x in pos2 if x['weak']), 99)
        if b2 > b1 and len(pos2) >= min(8, len(pos)): pos, snap = pos2, 2
    weak = [x for x in pos if x['weak']]
    best = weak[0]['p'] if weak else None
    cps = s['cps'] if s['cps'] is not None else cps_med[(s['cc'], s['niche'])]
    visits = s['volume'] * min(cps, 1.0) * SHARE[best - 1] if best else 0
    drs = [x['dr'] for x in pos if x['dr'] is not None]
    keys.append(dict(s, status='ok', snap=snap, n_top10=len(pos), n_top20=n20, best_pos=best, visits=round(visits), cps_used=cps,
                     closed=bool(n20 is not None and n20 <= CLOSED_N and not weak), weak_n=len(weak),
                     why=collections.Counter(w for x in weak for w in x['weak']), owner_n=sum(x['owner'] for x in pos),
                     dr_median=statistics.median(drs) if drs else None, dr_known=len(drs), top=[f"{x['p']}:{x['host']}:{x['dr']}:{'+'.join(x['weak'])}" for x in pos]))
SUF = os.environ.get('NICHE_SUFFIX', '')
with open(f'{D}/keys-scored{SUF}.jsonl', 'w') as fh:
    for k in keys: fh.write(json.dumps(k, ensure_ascii=False, default=dict) + '\n')
vol = collections.defaultdict(int); bvol = collections.defaultdict(int)
for r in KW: vol[(r['cc'], r['niche'], r['lang'])] += r['volume']
for r in KW_ALL:
    if brand(r): bvol[(r['cc'], r['niche'], r['lang'])] += r['volume']
out = []
for (cc, nid), g in itertools.groupby(sorted(keys, key=lambda k: (k['cc'], k['niche'])), key=lambda k: (k['cc'], k['niche'])):
    g = [k for k in g if k['status'] == 'ok']
    if not g: continue
    lang = g[0]['lang']; nv = vol[(cc, nid, lang)]; sv = sum(k['volume'] for k in g); sv_vis = sum(k['visits'] for k in g)
    head = [k for k in g if k['n_top20'] is not None]
    closed_head = sum(k['closed'] for k in head)
    heads = sorted(g, key=lambda k: -k['volume'])[:3]
    noweak_head = sum(1 for k in heads if not k['best_pos'])
    drs = [k['dr_median'] for k in g if k['dr_median'] is not None]
    pos_total = sum(k['n_top10'] for k in g)
    why = sum((k['why'] for k in g), collections.Counter())
    out.append(dict(cc=cc, niche=nid, name=seeds[nid]['name'], bet=seeds[nid]['bet'], lang=lang, niche_volume=nv, brand_volume=bvol[(cc, nid, lang)], sample_keys=len(g), sample_volume=sv,
                    sample_visits=sv_vis, est_visits=round(sv_vis * nv / sv) if sv else 0, weak_keys=sum(1 for k in g if k['best_pos']),
                    best_pos_median=statistics.median([k['best_pos'] for k in g if k['best_pos']]) if any(k['best_pos'] for k in g) else None,
                    closed_head=f'{closed_head}/{len(head)}', noweak_head=f'{noweak_head}/{len(heads)}', culled=noweak_head >= 2 and sum(1 for k in g if k['best_pos']) < len(g) / 3, dr_median=statistics.median(drs) if drs else None,
                    owner_share=round(sum(k['owner_n'] for k in g) / pos_total, 2) if pos_total else None,
                    weak_ugc=why['ugc'], weak_low_dr=why['low_dr'], weak_lang=why['lang'],
                    top20_head=statistics.mean([k['n_top20'] for k in head]) if head else None))
with open(f'{D}/niches{SUF}.csv', 'w') as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
print(f'keys scored: {sum(k["status"]=="ok" for k in keys)}, errors: {sum(k["status"]=="error" for k in keys)}; niches: {len(out)}')
