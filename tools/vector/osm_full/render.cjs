const { chromium } = require('playwright-core');
const http = require('http'); const fs = require('fs'); const path = require('path');
const cfg = JSON.parse(process.argv[2] || '{}');
const root = path.resolve(__dirname, '..', '..', '..'); // repo root
const vec = path.resolve(__dirname, '..'); // tools/vector
const types = {'.html':'text/html; charset=utf-8','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json','.pbf':'application/x-protobuf','.mvt':'application/vnd.mapbox-vector-tile'};
const server = http.createServer((req, res) => {
  let u = decodeURIComponent(req.url.split('?')[0]);
  if (u === '/config.json') { res.writeHead(200, {'Content-Type':'application/json'}); res.end(JSON.stringify(cfg)); return; }
  let file;
  if (u.startsWith('/tiles/')) file = path.join(root, 'cache', 'osm_full', 'tiles', u.slice(7));
  else if (u.startsWith('/glyphs/')) file = path.join(vec, 'fonts', u.slice(8));
  else if (u.startsWith('/node_modules/')) file = path.join(vec, u.slice(1));
  else if (u.startsWith('/osm_full/')) file = path.join(vec, u.slice(1));
  else if (u === '/') file = path.join(__dirname, 'index.html');
  else file = path.join(vec, u);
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
  const page = await browser.newPage({ viewport: { width: cfg.cssWidth, height: cfg.cssHeight }, deviceScaleFactor: cfg.scale || 1 });
  page.on('console', m => { if (m.type() === 'error') console.error('PAGE', m.text()); });
  page.on('pageerror', e => console.error('PAGEERROR', e.message));
  await page.goto(`http://127.0.0.1:${port}/`, { waitUntil: 'domcontentloaded' });
  try { await page.waitForFunction('window.__ready === true', null, { timeout: 120000 }); }
  catch (e) { console.error('WAIT TIMEOUT'); }
  await page.locator('#map canvas').screenshot({ path: cfg.out });
  await browser.close(); server.close();
})().catch(e => { console.error(e); process.exit(1); });
