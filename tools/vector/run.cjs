const { chromium } = require('playwright-core');
const { spawn } = require('child_process');
(async () => {
  const srv = spawn(process.execPath, ['server.mjs'], { cwd: __dirname, stdio: 'ignore' });
  await new Promise(r => setTimeout(r, 800));
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox'] });
  const page = await browser.newPage({ viewport: { width: 1028, height: 1541 }, deviceScaleFactor: 1 });
  page.on('console', m => console.log('CONSOLE', m.type(), m.text()));
  page.on('pageerror', e => console.log('PAGEERROR', e.message));
  page.on('requestfailed', r => console.log('REQFAIL', r.url(), r.failure()?.errorText));
  await page.goto('http://127.0.0.1:8765/render.html', { waitUntil: 'networkidle' });
  await page.waitForTimeout(6000);
  console.log('ready?', await page.evaluate('window.__ready'));
  await page.locator('#map canvas').screenshot({ path: 'out-spike.png' });
  await browser.close(); srv.kill();
})();
