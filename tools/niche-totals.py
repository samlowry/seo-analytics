#!/usr/bin/env python3
"""Итог по странам: сумма строгих визитов открытых ниш выше порога объёма (0,5 % спроса страны), визитов в месяц.
Запуск: python3 tools/niche-totals.py niche-scan/data/niches.csv [ещё csv...]"""
import csv, sys
for f in sys.argv[1:]:
    rr = list(csv.DictReader(open(f))); out = []
    for cc in ['UZ', 'KZ', 'AZ', 'KG', 'MD', 'PK']:
        r = [x for x in rr if x['cc'] == cc]; tot = sum(int(x['niche_volume']) for x in r)
        s = sum(float(x['est_visits']) for x in r if x['culled'] != 'True' and int(x['niche_volume']) >= tot * 0.005)
        out.append(f'{cc} {s / 1e3:.0f}k')
    print(f.split('/')[-1], ' '.join(out))
