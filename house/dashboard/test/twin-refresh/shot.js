// node shot.js <query> <out.png> [steps json]
const { chromium } = require('playwright');
(async () => {
  const [,, q, out, stepsJson] = process.argv;
  const browser = await chromium.launch({ args: ['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: Number(process.env.W||1400), height: Number(process.env.H||800) }, deviceScaleFactor: Number(process.env.DPR||1) });
  page.on('console', m => { const t = m.text(); if (/rt-twin|error|Error/i.test(t)) console.log('[page]', t.slice(0, 240)); });
  page.on('pageerror', e => console.log('[pageerror]', e.message));
  await page.goto('http://127.0.0.1:' + (process.env.PORT || 8766) + '/index.html?' + q);
  await page.waitForFunction(() => window.__card && window.__card._modelready, null, { timeout: 90000 });
  await page.waitForTimeout(1500);
  for (const s of JSON.parse(stepsJson || '[]')) {
    if (s.js) { const r = await page.evaluate(s.js); if (r !== undefined) console.log('js>', JSON.stringify(r)); }
    if (s.wait) await page.waitForTimeout(s.wait);
    if (s.shot) await page.screenshot({ path: s.shot });
    if (s.click) { const r = await page.evaluate(s.click); if (r) await page.mouse.click(r[0], r[1]); }
  }
  console.log('stat', JSON.stringify(await page.evaluate(() => window.__stat())));
  await page.screenshot({ path: out });
  await browser.close();
})();
