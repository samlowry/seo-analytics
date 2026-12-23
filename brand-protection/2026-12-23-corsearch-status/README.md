# Сколько подали в Corsearch и сколько снято — сверка на 23.12.2026

Ответ Corsearch (Giulia, письмо Максиму, получено 23.12.2026): «all 1,838 websites and domains have been
actioned, and 604 are currently down». Остальные идут в Advanced Enforcement после отказа регистратора,
хостинга/CDN, DNS.

## Что подавали мы — 1 833

- 1 814 — страйк-лист `brand-protection/2026-09-28/strike/strike-list.csv` (ветка `brand-scan-2026-09-28`),
  только сайты с видео, подтвердившим нарушение;
- 7 сайтов — `brand-protection/2026-11-03-trustpilot/upload-sites.csv`, в страйк-лист не входят;
- 10 страниц Trustpilot — `brand-protection/2026-11-03-trustpilot/upload-trustpilot.csv`;
- 2 чешских — `mostbet-czechia.cz`, `dobirkazdarma.cz` (`brand-protection/2026-11-20/takedown-send.csv`,
  ветка `cz-takedown-2026-11-20`).

## Как получается 1 838

1 833 наших + 10 сайтов, которые Corsearch подал сам (видны в отчёте о снятых 16.12, см.
`brand-protection/2026-12-16-corsearch/README.md`, ветка `evidence-panel`) − 5 отозванных (`strike/withdrawals.csv`: четыре `.help`
и `mostbet-kg.kg`) = 1 838. Сходится до сайта, но поштучного списка от Corsearch нет — это сверка
сумм, а не доменов.

## Чего в подаче нет — и это правильно

3 424 в `brand-scan/report/takedown-send.csv` — все нарушители по скану 13.10.2026. Видео сняли по 2 537,
нарушение подтвердилось у 1 814 — их и подали. «Подали вдвое больше, исполнили половину» — неверно:
3 424 в Corsearch не уходили.

## Снято

- 16.12.2026 — 592 по отчёту (`brand-protection/2026-12-16-corsearch/domains.csv`, ветка `evidence-panel`), 581 из нашего списка;
- 23.12.2026 — 604 по письму.
