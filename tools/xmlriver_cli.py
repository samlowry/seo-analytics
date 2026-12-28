"""Выдача Google через команду `xmlriver` (https://gitlab.dats.tech/datsteam/seo-double-global/xmlriver).
Ключ и повторы временных ошибок — на ней; сюда приходит XML как есть, ответ с <error> тоже."""
import subprocess
from xml.sax.saxutils import escape


def google_xml(query, country, lr, page=None, device='desktop', ai=False):
    cmd = ['xmlriver', 'google', '--raw', '--country', str(country), '--lr', lr, '--device', device]
    if page is not None: cmd += ['--page', str(page)]
    if ai: cmd.append('--ai')
    try: p = subprocess.run(cmd + ['--', query], stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8')
    except FileNotFoundError: raise SystemExit('Нет команды xmlriver: uv tool install git+https://gitlab.dats.tech/datsteam/seo-double-global/xmlriver.git')
    if p.returncode == 2: raise SystemExit(p.stderr.strip())  # нет ключа или неверный вызов — повторять нечего
    # временная ошибка, пережившая повторы, и обрыв сети помечаются 999: такие файлы переснимаются
    if p.returncode and (not p.stdout.strip() or any(f'<error code="{c}"' in p.stdout for c in (101, 110, 111, 115, 201, 202, 500))):
        return f'<yandexsearch><response><error code="999">{escape(p.stderr.strip()[-300:])}</error></response></yandexsearch>'
    return p.stdout
