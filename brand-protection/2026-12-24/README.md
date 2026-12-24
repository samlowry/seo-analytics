# Срез 2026-12-24: нарушители из кросс-проверки и производные от Behance

Откуда: очередь «Проверка кросса» из квартальной таблицы выдачи (срез `cross-check-2026-12-23`) плюс то, на что
ссылаются найденные там страницы Behance: сайты, цепочки, сети. Каждая цель проверена из гео своей строки
(AR, CZ, PK), вся цепочка — из той же страны.

## Итог: `takedown-send.csv`

26 целей: 21 новая в `takedown-send.csv` (на каждую записано и принято видео) и 5 на повтор в `resend.csv`:

- **8 новых сайтов:** amigosdomindelo.pt, covidbrno.cz, lazneizra.cz, mostbet-polska-online.com, mostbet-pt.bet,
  mostbet-slovak.com, mostbetmx.casino, mostbett.co.in;
- **13 новых страниц (`kind=url`, снос по адресу):** 13 проектов Behance.

covidbrno.cz в `takedown-send.csv` и на панели записан страницей (`kind=url`), но 25.12.2026 из CZ весь домен,
любой путь, отдаёт `301` на lazneizra.cz. Это не одна взломанная страница, а редирект всего домена, поэтому в
письме он стоит в разделе доменов.
- **5 сайтов на повтор:** подавались раньше и живы: mostbet.de.com, mostbetdeutschland.de, mostbet.fyi, mostbett.de
  (strike 28.09.2026), mostbet-czechia.cz (отправлен 23.11.2026).

Столбцы — те, что читает панель доказательств: `domain` (домен сайта, у страницы — её ключ в
`evidence/results.jsonl`), `url` (адрес страницы), `kind` (site — снос домена, url — снос только страницы),
`geo`, `category`, `checker_note`, `reason`, `brand_at_end` (чем кончилась цепочка на видео), `final_url`,
`not_in_corsearch`, `sent_to_corsearch`. Сайты на повтор — отдельно, в `resend.csv`: их строки и ролики
остаются в панели из прежних срезов. Сегодняшний скан подтвердил, что все пять по-прежнему ведут на чужие
казино; трекер log.mostbett.de, через который идут оба немецких сайта, сам стоит на домене с именем Mostbet.

Письмо в Corsearch — `corsearch-2026-12-24.txt` (английский, только списки).

Пересобрать: `python3 brand-protection/2026-12-24/build-takedown.py`.

## Сети

- **Behance → мост-сайт → казино.** 13 проектов Behance под именем Mostbet ведут на четыре сайта:
  - mostbet-pt.bet (9 проектов) → onlinecasinoportugal.vip/play → Lucky Star или Mango dorado;
  - mostbet-slovak.com (2) → mostbet-polska-online.com/go → Lucky Star или Mango dorado;
  - mostbet.fyi (1) → Fairplay;
  - mostbet.de.com (1) → log.mostbett.de → Boomerang.
- **Один шаблон, один хозяин:** у amigosdomindelo.pt и mostbet-polska-online.com одинаковые кнопки
  `btn-href` с адресом в base64 в `data-href`. Оба ведут на Lucky Star (luckyaacx.life, `p=w9ra`). Текст amigos
  сравнивает Mostbet, Solverde.pt, 888 и Estoril, а все кнопки ведут на Lucky Star.
- **Немецкая сеть:** в подвале mostbetdeutschland.de и mostbet.de.com есть ссылки на mostbets-uzb.com,
  mostbetprt.com, mostbethu.bet, mostbet-nepal.org, mostbet-mar.com. Все они сегодня ведут на Mostbet и
  в список не входят.
- **Чешская цепочка:** covidbrno.cz (весь домен, `301`) → lazneizra.cz → Win Beast или Mino Casino.

## Исключено, с причиной

- fightmatrix.com — статья; ссылка «Mostbet Pakistan» ведёт на mostbet-betting.pk, а оттуда на Mostbet
  (`pid=459547`). Кросса нет.
- hoteldario.com — статья на взломанном сайте; 1xBet упомянут только в тексте, ссылок на конкурентов нет.
- sunenergypoland — ссылка мёртвая; взломанная страница, на ней только Mostbet.
- thetekfirm.com — хостинг приостановил аккаунт (Account Suspended); видео — заметка о том, что страницы нет.
- mostbet-bk.com, mostbet-bk.pl — трекер vs66cd75semb.com мёртв, куда вели, не доказать. mostbet-bk.in и
  mostbet-bk.cz ведут на Mostbet. mostbet-bk.de — парковка. mostbet-portugal.info — мёртв.
- Старые страницы Trustpilot — уже сняты, своих доказательств на них нет.

## Как записаны видео

Все 21 приняты, последние кадры просмотрены. 15 записаны настоящим нажатием кнопки. В 6 нажатие не сдвинуло
страницу, и запись открыла адрес той же кнопки из её `data-href` — так, как это делает её скрипт: Behance
213624715, 213624789, 216226089, 216309697, mostbet-slovak.com, mostbet-polska-online.com. Это записано
в `evidence/actions.log` строкой «the button's own address (data-href)».

## Как сделано

1. `candidates.tsv` → `gate.tsv`: сверка с нашими доменами (our-domains.txt и реестр сканера), базой Corsearch,
   классом из сентябрьского скана, takedown, strike и снятыми на 16.12.
2. Скан `brand-scan.py` (http → browser → mbpages) из AR, CZ, PK, затем `brand-scan-report.py`,
   `brand-site-features.py`, `brand-classify.py`.
3. Видео: `tools/brand-evidence-video.py ... --plans evidence-plans.jsonl --proxy socks5://127.0.0.1:7892`,
   выход переключается `geo-browser <cc>`. Для страниц площадок записывается двухшаговая цепочка `then`:
   клик со страницы Behance, подтверждение «Continuar», затем кнопка промежуточного сайта.
