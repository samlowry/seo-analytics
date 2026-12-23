// Второй проход: на странице нажимается каждая кнопка/ссылка с призывом (регистрация, бонус, играть),
// записывается, куда уводит — новая вкладка или переход в той же.
//   node tools/cross-check-click.mjs <url> [<url> …]
import fs from 'fs'; import { createRequire } from 'module';
const { chromium } = createRequire(import.meta.url)('playwright');
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36';
const CTA = /registr|rejestr|vytvořit|vstoupit|přihlá|zaloguj|zagraj|hraj|bonus|odebrat|získat|odbierz|jugar|regístr|bono|play|sign ?up|claim|get|join|graj|apk|stáhn|pobierz|download|jogar|registar|registe|apostar|regisztr|játsz|bónusz|регистр|играть|бонус|скачать|войти|rekister|pelaa|kirjaudu|bonus|zum casino|go\/|wett/i;
const b = await chromium.launch({ headless: true, channel: 'chrome', proxy: process.env.PROXY ? { server: process.env.PROXY } : undefined });
const out = [];
for (const url of process.argv.slice(2)) {
  const ctx = await b.newContext({ userAgent: UA, locale: 'en-US', viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  await p.goto(url, { referer: 'https://www.google.com/', waitUntil: 'domcontentloaded', timeout: 45000 }).catch(() => {});
  await p.waitForLoadState('networkidle', { timeout: 12000 }).catch(() => {});
  const landed = p.url();
  const els = await p.$$('a, button, [onclick], [role=button]');
  const cands = [];
  for (const e of els) {
    const t = ((await e.innerText().catch(() => '')) || (await e.getAttribute('aria-label').catch(() => '')) || '').trim().replace(/\s+/g, ' ');
    if (t && t.length < 60 && CTA.test(t) && (await e.isVisible().catch(() => false))) cands.push(t);
  }
  const uniq = [...new Set(cands)].slice(0, 8);
  const res = { url, landed, clicks: [] };
  for (const t of uniq) {
    const q = await ctx.newPage();
    await q.goto(landed, { referer: 'https://www.google.com/', waitUntil: 'domcontentloaded', timeout: 45000 }).catch(() => {});
    await q.waitForLoadState('networkidle', { timeout: 10000 }).catch(() => {});
    const chain = [];
    const popupP = ctx.waitForEvent('page', { timeout: 12000 }).catch(() => null);
    q.on('framenavigated', f => { if (f === q.mainFrame()) chain.push(f.url()); });
    const el = q.getByText(t, { exact: true }).first();
    await el.click({ timeout: 8000 }).catch(e => chain.push('noclick'));
    const pop = await popupP;
    let popChain = [];
    if (pop) { pop.on('framenavigated', f => { if (f === pop.mainFrame()) popChain.push(f.url()); }); await pop.waitForLoadState('domcontentloaded', { timeout: 20000 }).catch(() => {}); await pop.waitForTimeout(8000); popChain.push(pop.url()); }
    else await q.waitForTimeout(8000);
    res.clicks.push({ text: t, sameTab: [...new Set(chain)], finalSame: q.url(), popup: [...new Set(popChain)], popupTitle: pop ? await pop.title().catch(() => '') : '' });
    await q.close(); if (pop) await pop.close().catch(() => {});
  }
  out.push(res); console.log(JSON.stringify(res, null, 1));
  await ctx.close();
}
await b.close();
fs.mkdirSync(process.env.OUT || 'brand-protection/2026-12-23-cross-check/run', { recursive: true });
fs.writeFileSync((process.env.OUT || 'brand-protection/2026-12-23-cross-check/run') + '/clicks.json', JSON.stringify(out, null, 1));
