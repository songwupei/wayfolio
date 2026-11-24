import http from 'http'; import fs from 'fs'; import path from 'path'; import url from 'url';
const root = process.cwd();
const types = {'.html':'text/html; charset=utf-8','.mjs':'text/javascript','.js':'text/javascript','.geojson':'application/json','.pbf':'application/x-protobuf','.css':'text/css'};
http.createServer((req,res)=>{
  let p = decodeURIComponent(url.parse(req.url).pathname);
  if (p === '/') p = '/render.html';
  const f = path.join(root, p);
  fs.readFile(f, (err,data)=>{
    if (err) { res.writeHead(404); res.end('not found'); return; }
    res.writeHead(200, {'Content-Type': types[path.extname(f)] || 'application/octet-stream'});
    res.end(data);
  });
}).listen(8765, '127.0.0.1', ()=>console.log('server on 8765'));
