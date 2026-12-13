// node shoot.cjs [tx|rx|all] [view,view,...]   -> ../previews/<dev>_<view>.png, transparent background, rendered by three.js from the real .glb
// Serves the repository root on a local port (nothing leaves the machine), uses the Chromium that Playwright already has.
const http = require('http'), fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..', '..', '..');
const REAL_ROOT = fs.realpathSync(ROOT);
const { chromium } = require(path.join(ROOT, 'apps', 'web', 'node_modules', 'playwright'));
const OUT = path.resolve(__dirname, '..', 'previews');
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.glb': 'model/gltf-binary', '.json': 'application/json', '.png': 'image/png' };

const server = http.createServer((req, res) => {
  let p;
  try { p = path.resolve(ROOT, '.' + decodeURIComponent(req.url.split('?')[0])); } catch { res.writeHead(400); return res.end(); }
  // inside ROOT only: a prefix test would also let through a sibling folder named like ROOT + "x"
  const rel = path.relative(ROOT, p);
  const outside = rel === '..' || rel.startsWith('..' + path.sep) || path.isAbsolute(rel);
  if (outside || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  // and the file itself, links followed, is inside ROOT too (a symlink could point anywhere)
  const real = path.relative(REAL_ROOT, fs.realpathSync(p));
  if (real === '..' || real.startsWith('..' + path.sep) || path.isAbsolute(real)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'content-type': MIME[path.extname(p)] || 'application/octet-stream' });
  fs.createReadStream(p).pipe(res);
});

(async () => {
  const devs = (process.argv[2] || 'all') === 'all' ? ['tx', 'rx'] : [process.argv[2]];
  const views = (process.argv[3] || 'hero,back,detail,inside,explode').split(',');
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const port = server.address().port;
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  for (const dev of devs) for (const view of views) {
    const page = await browser.newPage({ viewport: { width: 1400, height: 1900 } });
    const logs = [];
    page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) logs.push(m.text().slice(0, 160)); });
    page.on('pageerror', (e) => logs.push('PAGEERROR ' + String(e).slice(0, 200)));
    await page.goto(`http://127.0.0.1:${port}/design/blender/web/preview/index.html?dev=${dev}&view=${view}&w=${view === 'detail' ? 1400 : 2400}&h=${view === 'detail' ? 1900 : 3200}`);
    try { await page.waitForFunction('window.__done', null, { timeout: 120000 }); } catch (e) { logs.push('timeout'); }
    const info = await page.evaluate('window.__done');
    // crop to the object (alpha > 0) with a margin, so the picture is not mostly empty; close-ups already fill the frame
    const data = await page.evaluate((crop) => {
      const c = document.querySelector('canvas');
      if (!crop) return c.toDataURL('image/png');
      const t = document.createElement('canvas'); t.width = c.width; t.height = c.height;
      const g = t.getContext('2d'); g.drawImage(c, 0, 0);
      const d = g.getImageData(0, 0, c.width, c.height).data;
      let x0 = c.width, y0 = c.height, x1 = 0, y1 = 0;
      for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) if (d[(y * c.width + x) * 4 + 3] > 8) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
      const pad = Math.round(0.06 * Math.max(x1 - x0, y1 - y0));
      x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad); x1 = Math.min(c.width - 1, x1 + pad); y1 = Math.min(c.height - 1, y1 + pad);
      const o = document.createElement('canvas'); o.width = x1 - x0 + 1; o.height = y1 - y0 + 1;
      o.getContext('2d').drawImage(t, x0, y0, o.width, o.height, 0, 0, o.width, o.height);
      return o.toDataURL('image/png');
    }, view !== 'detail');
    fs.writeFileSync(path.join(OUT, `${dev}_${view}.png`), Buffer.from(data.split(',')[1], 'base64'));
    console.log(dev, view, JSON.stringify(info), logs.slice(0, 4).join(' | '));
    await page.close();
  }
  await browser.close();
  server.close();
})().catch((e) => { console.error(e); process.exit(1); });
