const { chromium } = require('playwright-core');
const http = require('http'); const fs = require('fs'); const path = require('path');
const cfg = JSON.parse(process.argv[2] || '{}');
const root = __dirname;
const types = {'.html':'text/html; charset=utf-8','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json','.pbf':'application/x-protobuf','.png':'image/png'};
const server = http.createServer((req, res) => {
  let u = decodeURIComponent(req.url.split('?')[0]);
  if (u === '/') u = '/index.html';
  const file = path.join(root, u);
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); res.end('not found'); return; }
    res.writeHead(200, {'Content-Type': types[path.extname(file)] || 'application/octet-stream'});
    res.end(data);
  });
});
(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const port = server.address().port;
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox', '--disable-dev-shm-usage'] });
  const page = await browser.newPage({ viewport: { width: cfg.width || 1200, height: cfg.height || 900 }, deviceScaleFactor: 1 });
  page.on('console', m => { if (m.type() === 'error') console.error('PAGE', m.text()); });
  page.on('pageerror', e => console.error('PAGEERROR', e.message));
  page.on('requestfailed', r => console.error('REQFAIL', r.url().slice(0, 120), r.failure() && r.failure().errorText));
  await page.goto(`http://127.0.0.1:${port}${cfg.path || '/'}`, { waitUntil: 'domcontentloaded' });
  try {
    await page.waitForFunction('window.__ready === true', null, { timeout: 90000 });
  } catch (e) {
    console.error('WAIT TIMEOUT, screenshot anyway');
  }
  await page.locator('#map canvas').screenshot({ path: cfg.out || path.join(__dirname, 'ofm_zh.png') });
  await browser.close(); server.close();
})().catch(e => { console.error(e); process.exit(1); });
