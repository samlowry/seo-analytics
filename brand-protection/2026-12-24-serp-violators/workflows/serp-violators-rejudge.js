export const meta = {
  name: 'serp-violators-rejudge',
  description: 'Re-judge flagged SERP hosts of one geo with the live probe data, then adversarially verify',
  phases: [{ title: 'Rejudge' }, { title: 'Verify' }],
}
const { dir, cc, batch, hosts } = args
const prior = hosts
const RULES = `Правила владельца (Сэм), по ним и только по ним выносится вердикт:
1. Нарушитель — тот, кто использует марку Mostbet (в домене, в title, страница про Mostbet, ранжируется по запросу с Mostbet) и уводит посетителя к другому бренду: реклама, кнопки, ссылки, редирект на чужое казино/букмекера. Это «кросс».
2. Mostbet в домене (или поддомене) — нарушитель при любом содержимом, если ведёт не на Mostbet: приманка (внутри чужой бренд), редирект на чужую рефку, парковка с рекламой, или содержимое вообще не про ставки (дискредитация).
3. Аффилиатский сайт (не обзорник, не рейтинг) не может кросить разные бренды: страница или сайт «под Mostbet» с кнопками/рефками на чужие бренды — нарушитель.
4. Обзорники, рейтинги букмекеров, сравнения, новости и медиа, форумы, каталоги приложений, где Mostbet — один из многих брендов, — НЕ нарушители: им можно упоминать разные бренды. Исключение — подмена: страница называется Mostbet, а кнопки «Mostbet» (логотип, «перейти на сайт Mostbet», бонус Mostbet) ведут на чужой бренд — тогда нарушитель. Исключение действует для любого сайта: известность портала, легальность бренда-получателя и модель заработка сайта его не отменяют. Чужие бренды в боковом рейтинге под своими именами — не подмена.
5. Взломанные сайты (чужая тема — отель, школа, госсайт — и вдруг страница про Mostbet): если страница ведёт на Mostbet или никуда — НЕ нарушитель. Если взломанная страница кросит (ссылки/кнопки на чужие бренды) — нарушитель.
6. Собственный сайт конкурента-оператора, который марку Mostbet не использует, — НЕ нарушитель.
7. Сайт, который ведёт на сам Mostbet (рефка Mostbet pid=…, зеркала Mostbet вида *mb.com, сайты-посредники, которые в итоге приводят на Mostbet), — НЕ нарушитель.
Если данных не хватает (страница не открылась ни в скане, ни в живой проверке; кнопки не пройдены до получателя) — вердикт unclear с причиной, а не догадка.`
const DATA = `Данные страны ${cc}:
- ${dir}/${cc}/bundle.jsonl — по строке на хост: класс сканера, адреса в выдаче (serp), куда ведут ссылки главной (home_destinations) и страниц из выдачи (page_destinations), пути к сохранённому HTML (gzip).
- ${dir}/${cc}/probe.jsonl — НОВОЕ: живая проверка страниц из выдачи браузером Camoufox из ${cc} с переходом из Google. По строке на страницу: status, title, final, html (сохранённая страница, gzip), mb_mentions, followed — ссылки с именем Mostbet или призывом (text, href, mb=есть ли Mostbet в тексте/адресе ссылки) и куда каждая привела (final, title, hops). Если в followed переход кончился на хосте вида *mb.com, mostbet*, или с pid= Mostbet — это Mostbet. Переход на чужое казино — смотри final и title.
Если у одного url в probe.jsonl несколько строк — верна последняя (повтор с долгим ожиданием). Читай через zcat/python. Сеть не трогай: никаких curl/браузеров. Если ссылка в followed кончилась ошибкой — смотри href и HTML.`
const VERDICT = { type: 'object', properties: { verdicts: { type: 'array', items: { type: 'object', properties: {
  host: { type: 'string' }, url: { type: 'string' },
  verdict: { type: 'string', enum: ['violator', 'not_violator', 'unclear'] },
  rule: { type: 'string' },
  site_type: { type: 'string', description: 'монобренд-аффилиат | обзорник/рейтинг | новости/медиа | взломанный | оператор-конкурент | каталог приложений | партнёр Mostbet | парковка | прочее' },
  other_brands: { type: 'string', description: 'куда уводит: бренд и конечный хост, с какой кнопки' },
  reason: { type: 'string', description: '1–3 фразы: что на странице и по каким данным (скан или живая проверка)' },
  live: { type: 'string', description: 'что дала живая проверка: открылась / Cloudflare / таймаут / нет строки' } },
  required: ['host', 'url', 'verdict', 'rule', 'site_type', 'other_brands', 'reason', 'live'] } } }, required: ['verdicts'] }
const batches = []
for (let i = 0; i < prior.length; i += batch) batches.push(prior.slice(i, i + batch))
log(`${cc}: ${prior.length} хостов на пересмотр, ${batches.length} пачек`)
const judged = await pipeline(batches,
  (b, _, i) => agent(`${RULES}\n\n${DATA}\n\nПервый проход вынес вердикты по сохранённому скану, без живой проверки: они в ${dir}/${cc}/verdicts.json (поле verdicts, по host). Твои хосты: ${b.join(', ')}.\nПересмотри каждый с учётом probe.jsonl (строки с этим host) и прежних данных. Главное: для страницы про Mostbet пройди, куда ведут именно кнопки Mostbet, и отличи обзорник от монобренд-аффилиата по содержимому. Верни по одному вердикту на каждый host.`,
    { label: `rejudge:${cc}:${i}`, phase: 'Rejudge', schema: VERDICT }),
  (r, b, i) => {
    const flagged = (r?.verdicts || []).filter(v => v.verdict === 'violator')
    if (!flagged.length) return { verdicts: r?.verdicts || [], checks: [] }
    return agent(`${RULES}\n\n${DATA}\n\nЭти хосты признаны нарушителями. ОПРОВЕРГНИ каждый, где это возможно: найди в данных, почему это НЕ нарушитель (обзорник без подмены, взломанный без кросса, ведёт на Mostbet, данных на самом деле нет). Если опровергнуть нельзя — подтверди. Верни итоговый вердикт по каждому.\n${JSON.stringify(flagged)}`,
      { label: `verify:${cc}:${i}`, phase: 'Verify', schema: VERDICT })
      .then(v => ({ verdicts: r.verdicts, checks: v?.verdicts || [] }))
  })
const out = []
for (const j of judged.filter(Boolean)) {
  const chk = Object.fromEntries((j.checks || []).map(c => [c.host, c]))
  for (const v of j.verdicts) out.push(chk[v.host] ? { ...chk[v.host], second: v.verdict } : { ...v, second: v.verdict })
}
const seen = new Set(out.map(v => v.host))
const missing = prior.filter(h => !seen.has(h))
if (missing.length) log(`без вердикта: ${missing.join(', ')}`)
return { cc, verdicts: out, missing }
