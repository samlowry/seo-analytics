export const meta = {
  name: 'serp-violators-judge',
  description: 'Judge SERP candidate hosts of one geo against the owner rules, then adversarially verify violators',
  phases: [{ title: 'Judge' }, { title: 'Verify' }],
}
const { dir, cc, batch } = args
const RULES = `Правила владельца (Сэм), по ним и только по ним выносится вердикт:
1. Нарушитель — тот, кто использует марку Mostbet (в домене, в title, страница про Mostbet, ранжируется по запросу с Mostbet) и уводит посетителя к другому бренду: реклама, кнопки, ссылки, редирект на чужое казино/букмекера. Это «кросс».
2. Mostbet в домене (или поддомене) — нарушитель при любом содержимом, если ведёт не на Mostbet: приманка (внутри чужой бренд), редирект на чужую рефку, или содержимое вообще не про ставки (дискредитация).
3. Аффилиатский сайт (не обзорник, не рейтинг) не может кросить разные бренды: страница или сайт «под Mostbet» с кнопками/рефками на чужие бренды — нарушитель.
4. Обзорники, рейтинги букмекеров, сравнения, новости и медиа, форумы, каталоги приложений, где Mostbet — один из многих брендов, — НЕ нарушители: им можно упоминать разные бренды. Исключение — обман: страница называется Mostbet, а кнопки «Mostbet» ведут на чужой бренд (bait-and-switch) — тогда нарушитель. Исключение действует для любого сайта: известность портала, легальность бренда-получателя и модель заработка сайта его не отменяют.
5. Взломанные сайты (чужая тема — отель, школа, госсайт — и вдруг страница про Mostbet): если страница ведёт на Mostbet или никуда — НЕ наше дело, не нарушитель. Если взломанная страница кросит (ссылки/кнопки на чужие бренды) — нарушитель.
6. Собственный сайт конкурента-оператора (1xBet, Melbet, Betano и т.п.), который просто стоит в выдаче по нашему запросу и марку Mostbet не использует, — НЕ нарушитель по марке (просто конкурент).
7. Сайт, который ведёт на сам Mostbet (рефка Mostbet: pid=…, зеркала Mostbet вида *mb.com/…?pid=), — НЕ нарушитель, это партнёр Mostbet.
8. Официальные и наши сайты уже исключены.
Если данных не хватает (страница не открылась: Cloudflare, 403, мёртвая; кнопки не пройдены до получателя) — вердикт unclear с причиной, а не догадка.`
const DATA = `Данные: ${dir}/${cc}/bundle.jsonl — по строке на хост: класс сканера (category, tags, why), адреса в выдаче (serp: url, best_pos, queries), куда ведут ссылки главной (home_destinations: via, url, final_url, kind, brand, pid) и страниц из выдачи (page_destinations), пути к сохранённому HTML (html: *.http.html.gz, *.browser.html.gz, *.mbpages-res.json.gz и др.). Классы сканера описаны в ~/Developer/seo-analytics@takedown-2026-12-24/brand-protection/2026-09-28/brand-scan/CLASSES.md.
Читай HTML через zcat/python (gzip). Сеть не трогай: никаких curl/браузеров/geo-browser/geo2 — выход страны занят сканером; суди по сохранённому. Страна выдачи — ${cc}.`
const VERDICT = { type: 'object', properties: { verdicts: { type: 'array', items: { type: 'object', properties: {
  host: { type: 'string' }, url: { type: 'string', description: 'адрес из выдачи, о котором вердикт' },
  verdict: { type: 'string', enum: ['violator', 'not_violator', 'unclear'] },
  rule: { type: 'string', description: 'номер правила 1–7, по которому вердикт' },
  site_type: { type: 'string', description: 'монобренд-аффилиат | обзорник/рейтинг | новости/медиа | взломанный | оператор-конкурент | каталог приложений | партнёр Mostbet | прочее' },
  other_brands: { type: 'string', description: 'куда уводит, если уводит: бренд и конечный хост' },
  reason: { type: 'string', description: '1–3 фразы: что именно на странице, по каким данным' } },
  required: ['host', 'url', 'verdict', 'rule', 'site_type', 'other_brands', 'reason'] } } }, required: ['verdicts'] }
const hosts = args.hosts
const batches = []
for (let i = 0; i < hosts.length; i += batch) batches.push(hosts.slice(i, i + batch))
log(`${cc}: ${hosts.length} хостов, ${batches.length} пачек`)
const judged = await pipeline(batches,
  (b, _, i) => agent(`${RULES}\n\n${DATA}\n\nВынеси вердикт по каждому из этих хостов (по одному на хост; если в выдаче у хоста несколько адресов и они различаются по сути — по худшему): ${b.join(', ')}.\nДля каждого открой его строку в bundle.jsonl и сохранённый HTML страниц из выдачи и главной, проверь, куда ведут кнопки и ссылки (home_destinations/page_destinations: kind=other_gambling или чужой brand — признак кросса; pid Mostbet — партнёр). Отличай обзорник/рейтинг от монобренд-аффилиата по содержимому, а не по классу сканера.`,
    { label: `judge:${cc}:${i}`, phase: 'Judge', schema: VERDICT }),
  (r, b, i) => {
    const flagged = (r?.verdicts || []).filter(v => v.verdict !== 'not_violator')
    if (!flagged.length) return { verdicts: r?.verdicts || [], checks: [] }
    return agent(`${RULES}\n\n${DATA}\n\nПроверяющий отдела уже вынес эти вердикты «нарушитель» или «неясно». Твоя задача — ОПРОВЕРГНУТЬ каждый, где это возможно: найди в сохранённом HTML и данных bundle.jsonl, почему это НЕ нарушитель (обзорник/рейтинг, взломанный сайт без кросса, ведёт на сам Mostbet, конкурент без марки, данных нет). Если опровергнуть нельзя — подтверди. Для «неясно» реши, можно ли по данным вынести вердикт.\nВердикты: ${JSON.stringify(flagged)}\nВерни по одному вердикту на каждый host из списка — итоговый.`,
      { label: `verify:${cc}:${i}`, phase: 'Verify', schema: VERDICT })
      .then(v => ({ verdicts: r.verdicts, checks: v?.verdicts || [] }))
  })
const out = []
for (const j of judged.filter(Boolean)) {
  const chk = Object.fromEntries((j.checks || []).map(c => [c.host, c]))
  for (const v of j.verdicts) out.push(chk[v.host] ? { ...chk[v.host], first: v.verdict } : { ...v, first: v.verdict })
}
const seen = new Set(out.map(v => v.host))
const missing = hosts.filter(h => !seen.has(h))
if (missing.length) log(`без вердикта: ${missing.join(', ')}`)
return { cc, verdicts: out, missing }