// Проверка очереди «Проверка кросса»: каждая страница открывается браузером без окна
// в двух обличьях (Chrome с переходом из Google и Googlebot-смартфон). Считаются упоминания
// Mostbet, собираются внешние ссылки, ссылки-кнопки прослеживаются до конечного адреса.
//   node tools/cross-check.mjs brand-protection/2026-12-23-cross-check/queue.tsv
import fs from 'fs';
import path from 'path';
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const queue = process.argv[2];
const OUT = process.env.OUT || path.join(path.dirname(queue), 'run');
const PROXY = process.env.PROXY ? { server: process.env.PROXY } : undefined;  // напр. http://127.0.0.1:7892 — Протон нужной страны
fs.mkdirSync(OUT, { recursive: true });

const BRAND = /m[o0]st[\s_-]?bet|мост[\s_-]?бет/ig;
const BOOKIES = /1x(bet|bit|slots)|1win|melbet|betwinner|pin-?up|bet365|ggbet|gg\.bet|vavada|mostbett|fonbet|fon\.bet|22bet|parimatch|linebet|megapari|betandyou|olimp|leon|winline|stake|20bet|boomerang|sapphire|king ?maker|mino ?casino|voxcasino|twindor|bigclash|betexplorer|casino|kasyno|kasino|bet(?![a-z])/i;
const UA = {
  chrome: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36',
  gbot: 'Mozilla/5.0 (Linux; Android 6.0.1; Nexus 5X Build/MMB29P) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Mobile Safari/537.36 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)',
};

const rows = fs.readFileSync(queue, 'utf8').split('\n').map(l => l.split('\t'))
  .filter(c => /^https?:\/\//.test((c[2] || '').trim()));
const ONLY = process.env.GEO ? new RegExp('^' + process.env.GEO + '$', 'i') : null;  // только строки этой страны
const urls = [...new Set(rows.filter(c => !ONLY || ONLY.test(c[0].trim())).map(c => c[2].trim()))];
console.log(`строк с адресом ${rows.length}, адресов ${urls.length}`);

const slug = u => u.replace(/^https?:\/\//, '').replace(/[^a-z0-9]+/gi, '_').slice(0, 80);
const host = u => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return ''; } };

const browser = await chromium.launch({ headless: true, channel: 'chrome', proxy: PROXY });

async function follow(ctx, href) {
  // Конечный адрес ссылки: открыть в отдельной вкладке и дождаться, куда уведут (HTTP и JS-редиректы).
  const p = await ctx.newPage();
  const chain = [];
  p.on('framenavigated', f => { if (f === p.mainFrame()) chain.push(f.url()); });
  try {
    await p.goto(href, { timeout: 30000, waitUntil: 'domcontentloaded' });
    await p.waitForTimeout(6000);
  } catch (e) { chain.push('ERR ' + e.message.slice(0, 80)); }
  const title = await p.title().catch(() => '');
  await p.close();
  return { href, final: chain.filter(x => !x.startsWith('ERR')).at(-1) || '', chain: [...new Set(chain)].slice(0, 8), title: title.slice(0, 100) };
}

async function visit(url, mode) {
  const ctx = await browser.newContext({
    userAgent: UA[mode], locale: 'en-US',
    viewport: mode === 'gbot' ? { width: 412, height: 732 } : { width: 1440, height: 900 },
  });
  const p = await ctx.newPage();
  const nav = [];
  p.on('framenavigated', f => { if (f === p.mainFrame()) nav.push(f.url()); });
  const r = { url, mode, nav, status: null, error: '' };
  try {
    const resp = await p.goto(url, { timeout: 45000, waitUntil: 'domcontentloaded', referer: mode === 'chrome' ? 'https://www.google.com/' : undefined });
    r.status = resp?.status() ?? null;
    await p.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {});
    await p.waitForTimeout(3000);
  } catch (e) { r.error = e.message.slice(0, 120); }
  const html = await p.content().catch(() => '');
  const info = await p.evaluate(() => ({
    title: document.title,
    text: (document.body?.innerText || ''),
    links: [...document.querySelectorAll('a[href]')].map(a => ({ href: a.href, text: (a.innerText || a.getAttribute('aria-label') || a.querySelector('img')?.alt || '').trim().slice(0, 80) })),
  })).catch(() => ({ title: '', text: '', links: [] }));
  r.final = p.url();
  r.title = info.title.slice(0, 140);
  r.words = info.text.split(/\s+/).filter(Boolean).length;
  r.brandText = (info.text.match(BRAND) || []).length;
  r.brandHtml = (html.match(BRAND) || []).length;
  const own = host(r.final);
  const ext = info.links.filter(l => /^https?:/.test(l.href) && host(l.href) && host(l.href) !== own);
  // Ссылки, похожие на кнопку перехода к букмекеру: внешний букмекерский домен, путь вида /go/ /out/ /visit/,
  // анкор с брендом или призывом. Каждую прослеживаем до конца.
  const cta = info.links.filter(l => /^https?:/.test(l.href) && (
    (host(l.href) !== own && BOOKIES.test(l.href + ' ' + l.text)) ||
    /\/(go|out|visit|goto|redirect|link|click|aff|ref|play|bonus|reg)(\/|\?|=|$)/i.test(new URL(l.href).pathname + new URL(l.href).search) ||
    BRAND.test(l.text) || /(play|register|sign ?up|bonus|claim|zagraj|hraj|jugar|registr|скачать|играть|получить)/i.test(l.text)
  ));
  BRAND.lastIndex = 0;
  const seen = new Set();
  r.cta = [];
  for (const l of cta) { if (seen.has(l.href) || seen.size >= 12) continue; seen.add(l.href); r.cta.push({ text: l.text, ...(await follow(ctx, l.href)) }); }
  r.extDomains = [...new Set(ext.map(l => host(l.href)))].slice(0, 60);
  r.brandSnippets = [...info.text.matchAll(BRAND)].slice(0, 5).map(m => info.text.slice(Math.max(0, m.index - 80), m.index + 80).replace(/\s+/g, ' '));
  const base = path.join(OUT, `${slug(url)}.${mode}`);
  fs.writeFileSync(base + '.html', html);
  await p.screenshot({ path: base + '.png', fullPage: false }).catch(() => {});
  await ctx.close();
  return r;
}

const out = [];
const work = urls.flatMap(u => [[u, 'chrome'], [u, 'gbot']]);
await Promise.all([1, 2, 3, 4].map(async () => {
  while (work.length) {
    const [u, m] = work.shift();
    const r = await visit(u, m).catch(e => ({ url: u, mode: m, error: 'FAIL ' + e.message.slice(0, 120) }));
    out.push(r);
    console.log(`${m.padEnd(6)} ${String(r.status).padEnd(4)} brand ${r.brandText}/${r.brandHtml} cta ${r.cta?.length ?? 0}  ${u.slice(0, 90)}`);
  }
}));
await browser.close();
fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify(out, null, 1));
console.log('→', path.join(OUT, 'results.json'));
