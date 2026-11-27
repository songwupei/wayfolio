const { chromium } = require('playwright-core');
const http = require('http'); const fs = require('fs'); const path = require('path');
const cfg = JSON.parse(process.argv[2]);
const root = __dirname;
const types = {'.html':'text/html; charset=utf-8','.mjs':'text/javascript','.js':'text/javascript','.geojson':'application/json','.pbf':'application/x-protobuf','.png':'image/png'};
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split('?')[0]);
  let file;
  if (u === '/' ) file = path.join(root, 'render.html');
  else if (u === '/config.json') { res.writeHead(200, {'Content-Type':'application/json'}); res.end(JSON.stringify(cfg)); return; }
  else if (u.startsWith('/data/')) file = path.join(cfg.dataDir, path.basename(u));
  else if (u.startsWith('/icons/')) {
    file = path.join(cfg.iconDir, path.basename(u));
    if (!fs.existsSync(file) && cfg.fallbackIconDir) {
      file = path.join(cfg.fallbackIconDir, path.basename(u));
    }
  }
  else file = path.join(root, u);
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); res.end('not found'); return; }
    res.writeHead(200, {'Content-Type': types[path.extname(file)] || 'application/octet-stream'});
    res.end(data);
  });
});
(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const port = server.address().port;
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox'] });
  const page = await browser.newPage({ viewport: { width: cfg.cssWidth, height: cfg.cssHeight }, deviceScaleFactor: cfg.scale });
  page.on('pageerror', e => fs.appendFileSync('/tmp/wayfolio_vector.log', 'PAGEERROR '+e.message+'\n'));
  page.on('console', m => fs.appendFileSync('/tmp/wayfolio_vector.log', 'CONSOLE '+m.text()+'\n'));
  page.on('requestfailed', r => fs.appendFileSync('/tmp/wayfolio_vector.log', 'REQFAIL '+r.url()+' '+(r.failure()&&r.failure().errorText||'')+'\n'));
  await page.goto(`http://127.0.0.1:${port}/`, { waitUntil: 'networkidle' });
  await page.waitForFunction('window.__ready === true', null, { timeout: 90000 });
  await page.locator('#map canvas').screenshot({ path: cfg.out });
  await browser.close(); server.close();
})().catch(e => { console.error(e); process.exit(1); });
