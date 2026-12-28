#!/usr/bin/env python3
"""Контактные листы последних кадров принятых роликов — быстрый просмотр глазами.
  uv run -q --with pillow python tools/refilm-sheets.py <evidence> <куда> [--skip проверенные.txt]
Подпись: страна, домен, хост посадки, бренд. Список попавших доменов — <куда>/list.txt."""
import glob, json, sys
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image, ImageDraw
ev, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
skip = set(open(sys.argv[4]).read().split()) if len(sys.argv) > 4 else set()
W, H, C, R = 380, 238, 5, 6
items = []
for f in sorted(ev.glob('[A-Z][A-Z]/results.jsonl')):
    for l in open(f):
        r = json.loads(l)
        if r['accepted'] and r['domain'] not in skip: items.append((f.parent, r))
for n in range(0, len(items), C * R):
    S = Image.new('RGB', (C * W, R * (H + 28)), 'white'); d = ImageDraw.Draw(S)
    for i, (p, r) in enumerate(items[n:n + C * R]):
        x, y = (i % C) * W, (i // C) * (H + 28)
        png = p / (r['files'].get('png') or 'x')
        if png.exists():
            im = Image.open(png).convert('RGB'); im.thumbnail((W - 4, H)); S.paste(im, (x, y + 26))
        d.text((x + 2, y), f"{p.name} {r['domain'][:46]}", 'black')
        d.text((x + 2, y + 12), f"{urlsplit(r['final_url'] or '').hostname} [{r['landing']['brand']}]"[:60], 'blue')
    S.save(out / f'{n // (C * R):02}.jpg', quality=80)
(out / 'list.txt').write_text('\n'.join(r['domain'] for _, r in items) + '\n'); print(len(items))
