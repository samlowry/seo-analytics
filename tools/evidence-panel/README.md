# Панель доказательств нарушений

Список на снос (`brand-scan/report/takedown-send.csv`, 3 424 домена) с поиском. У каждого домена:
- текст нарушения;
- ролик, если есть: из пакета (1 814) или из отказа (723, помечен «не доказательство»);
- сохранённая главная: просмотр без скриптов и скачивание исходника;
- метка Corsearch и строка страйка;
- метка «отзыв жалобы запущен <дата>» из `strike/withdrawals.csv` среза (колонка `withdrawn`, пустая — дата не записана);
- метка «снят <дата>, жалоба отработана» из отчёта Corsearch о снятых: срез с `domains.csv`
  (колонка `taken_down`), дата — из имени среза. Первый такой срез — `2026-12-16-corsearch` (581 домен).
  У доменов с отзывом жалобы метка «снят» не ставится, остаётся «отзыв жалобы запущен».
  В `domain_name` отчёта бывает и адрес страницы: строка считается снятой, если `domain_name` без схемы, `www.`
  и косой черты в конце совпал с её ключом или с её адресом (`url`);
- метка «наша проверка <дата>: страница жива / страницы нет» из `live-check.csv` среза — это наша проверка, не
  отчёт Corsearch;
- метка «из очереди отдела: <статус>» и раздел «Очередь отдела», если адрес из очереди привёл к этой строке.

Фильтр статуса: «Снят», «В страйке, не снят», «Отзыв жалобы», «Очередь отдела» (строки с записью очереди и
проверенные без сноса), «Проверен, не берём» (только проверенные без сноса). На два последних фильтр по ролику
не действует.

## Очередь отдела и наша проверка

`checked.csv` в корне среза (необязательный) — статус каждого адреса из очереди, которую прислал отдел. Колонки:
`url, geo, source, status, status_text, note, targets`. `status`: `taken` (взят на снос), `resend` (на повторный
снос), `not_violation` (проверен, не нарушение), `dead` (марка есть, переход мёртв или страницы нет),
`not_checked` (не проверен). `targets` — ключи строк панели через пробел: домен или ключ страницы
(`behance_net_gallery_213624715_mostbet_app`), из любого среза. Запись прикрепляется к каждой такой строке и
строку не заменяет. Если `targets` пуст или ни одна строка не нашлась, адрес получает свою строку
(`kind=checked`, ключ `q:<адрес>`, класс «Проверен по очереди отдела»): без ролика, с итогом проверки.
Адрес из очереди ищется как есть, с `https://www.`, параметрами и косой чертой в конце.

`live-check.csv` в корне среза (необязательный) — наша проверка, жива ли страница. Колонки: `key, url, date,
live, note`; `live` — `True` или `False`, `key` — ключ строки (пустой — сверка по `url`), `date` — ISO,
`2026-12-25` (`25.12.2026` тоже читается). По ключу берётся запись с самой поздней датой.

Поиск находит домен и там, где он стоит в середине цепочки. Пример: у `mostbet-kg.kg` своего ролика
нет, но через него проходят 120 роликов редиректоров.

Данные — срезы `brand-protection/<дата>/`, сюда не копируются. Первый срез основной: `2026-09-28`
(ветка `brand-scan-2026-09-28`). Следующие добавлены позже: `2026-11-20` — ручная проверка
mostbet-czechia.cz и dobirkazdarma.cz (ветка `cz-takedown-2026-11-20`). У таких строк метка
«добавлен 20.11.2026, не в страйке»; когда домен отправлен в Corsearch на снос, в `takedown-send.csv` среза
ставится дата в колонку `sent_to_corsearch`, и метка меняется на «отправлен в Corsearch на снос <дата>»
(оба домена среза 2026-11-20 — 23.11.2026). `2026-12-24` — кросс-проверка квартальной таблицы и производные
от страниц Behance (ветка `takedown-2026-12-24`): 8 сайтов и 13 страниц, плюс `checked.csv` — 16 адресов очереди отдела.

Колонка `key` в `takedown-send.csv` (необязательная) — ключ ролика в `results.jsonl` и имя сохранённой страницы,
если они не совпадают с доменом строки: сайт сносят целиком, а ролик записан с его страницы (covidbrno.cz).
Ключ строки остаётся доменом.

Строка бывает не доменом, а страницей площадки (`kind=url` в `takedown-send.csv`): страница Behance или взломанного
сайта, снос по адресу, а не по домену. Ключ такой строки — ключ ролика в `results.jsonl`, адрес — колонка `url`,
класс «Страница площадки → нарушитель». Поиск по адресу с путём (`behance.net/gallery/216309885`) находит
только эту страницу, по одному домену (`behance.net`) — все страницы площадки. Список на снос в срезе — `brand-scan/report/takedown-send.csv`
или `takedown-send.csv` в корне среза. Если домен есть в нескольких срезах, берётся строка из более
позднего. Адреса файлов: `ev/<срез>/…`, `page/<срез>/<ключ>/<вариант>`; если файл страницы назван ключом ролика, хост
для относительных адресов передаётся в `?h=<домен>`.

```bash
A=~/Developer/seo-analytics@brand-scan-2026-09-28/brand-protection/2026-09-28
B=~/Developer/seo-analytics@cz-takedown-2026-11-20/brand-protection/2026-11-20
N=~/Developer/seo-analytics@takedown-2026-12-24/brand-protection/2026-12-24
C=~/Developer/seo-analytics@evidence-panel/brand-protection/2026-12-16-corsearch   # отчёт о снятых, файлов не даёт
python3 tools/evidence-panel/build_index.py $A $B $N $C tools/evidence-panel/data/data.json
python3 tools/evidence-panel/server.py $A $B $N --port 8790   # http://127.0.0.1:8790/
```

Только stdlib Python. Сервер отдаёт ролики с перемоткой (Range) и HTML из `.html.gz`. При просмотре
вырезаны `<script>` и `meta refresh`, стоит `CSP: sandbox`. Скачивание (`?dl=1`) отдаёт файл как есть.

## На VPS

Адрес — https://reports.apex-gravity.com/evidence/ (только из VPN, без входа через GitLab; остальной
сайт отчётов по-прежнему за входом). Ответы с `X-Robots-Tag: noindex, nofollow`.

- VPS `162.248.160.64`, пользователь `seoapps`, вход `ssh vps-seoapps`.
- Код: `~/apps/evidence-panel/` (`server.py`, `index.html`, `build_index.py`), список — `~/apps/evidence-panel/data/data.json`.
- Данные: `~/evidence-data/<срез>/` (`2026-09-28`, `2026-11-20`, `2026-12-24`): `evidence/` целиком (ролики пакета
  и отказа) и из `brand-scan/html/` только те варианты страниц, что есть в `data.json` (`page.all`).
- Сервис: user-юнит `evidence-panel.service`, `127.0.0.1:8085`, поднимается сам после перезагрузки.
- Маршрут: Caddy `~/caddy/Caddyfile`, блок `reports_app`: `/evidence` → 301 на `/evidence/`,
  `/evidence/*` → `127.0.0.1:8085` со снятием префикса, мимо `require_login`. Конфиг и юнит лежат
  в fair-pages-kit, `infra/vps/files/` (ветка `infra/vps-evidence-panel`).

Обновить данные (с мака). Отчёт о снятых (`2026-12-16-corsearch`) передаётся только в `build_index.py`:
файлов для показа в нём нет, в `ROOTS` и в юнит его не добавлять. Новый срез — ещё одно имя в `ROOTS`, плюс тот же путь в `ExecStart` юнита
(`~/.config/systemd/user/evidence-panel.service` и fair-pages-kit `infra/vps/files/systemd/`):

```bash
ROOTS=(~/Developer/seo-analytics@brand-scan-2026-09-28/brand-protection/2026-09-28 ~/Developer/seo-analytics@cz-takedown-2026-11-20/brand-protection/2026-11-20 ~/Developer/seo-analytics@takedown-2026-12-24/brand-protection/2026-12-24)
P=tools/evidence-panel
python3 $P/build_index.py "${ROOTS[@]}" brand-protection/2026-12-16-corsearch $P/data/data.json
for D in "${ROOTS[@]}"; do
  n=$(basename $D)
  python3 -c "import json,sys;d=json.load(open('$P/data/data.json'));print('\n'.join(sorted({f'{r[\"page\"].get(\"key\",r[\"domain\"])}.{k}.html.gz' for r in d['rows'] if r['page'] and r['src']=='$n' for k in r['page']['all']})))" > /tmp/html-list-$n.txt
  ssh vps-seoapps mkdir -p evidence-data/$n/brand-scan/html
  rsync -a --files-from=/tmp/html-list-$n.txt $D/brand-scan/html/ vps-seoapps:evidence-data/$n/brand-scan/html/
  rsync -a $D/evidence vps-seoapps:evidence-data/$n/
done
rsync -a $P/server.py $P/index.html $P/build_index.py vps-seoapps:apps/evidence-panel/
rsync -a $P/data/data.json vps-seoapps:apps/evidence-panel/data/
ssh vps-seoapps systemctl --user restart evidence-panel   # нужен после правки server.py или юнита
```

`index.html` и `data.json` сервер читает с диска на каждый запрос, поэтому после их замены перезапуск не нужен.
