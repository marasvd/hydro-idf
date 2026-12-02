// Evidencia reproducible para RNF-02 (WCAG 2.1 AA): axe-core + recorrido con Tab en Chrome real.
//
// Uso (con el servidor Django corriendo en http://127.0.0.1:8000):
//   npm i puppeteer-core axe-core
//   set CHROME_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe     (PowerShell: $env:CHROME_PATH="...")
//   set CSV=C:\ruta\a\backend\cp07\mesetas_sintetico.csv
//   node a11y_rnf02.mjs
// Variables opcionales: BASE (por defecto http://127.0.0.1:8000/), HEADLESS=0 para ver el navegador.
//   OFFLINE=1 sirve Leaflet/Plotly desde node_modules (npm i leaflet@1.9.4 plotly.js-dist-min@2.27.0).
//
// LIMITE: axe detecta solo una parte de los criterios WCAG; "0 violaciones" NO prueba conformidad.
import puppeteer from 'puppeteer-core';
import fs from 'fs';

const BASE = process.env.BASE || 'http://127.0.0.1:8000/';
const CHROME = process.env.CHROME_PATH;
const CSV = process.env.CSV;
if (!CHROME || !CSV) { console.error('Define CHROME_PATH y CSV (ver cabecera del archivo).'); process.exit(1); }

const axeSrc = fs.readFileSync('node_modules/axe-core/axe.min.js', 'utf8');
const AXE = { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] } };
const wait = ms => new Promise(r => setTimeout(r, ms));

const browser = await puppeteer.launch({ executablePath: CHROME, headless: process.env.HEADLESS !== '0', args: ['--no-sandbox'] });
const page = await browser.newPage();
await page.setViewport({ width: 1400, height: 900 });

if (process.env.OFFLINE === '1') {
  await page.setRequestInterception(true);
  page.on('request', req => {
    const u = req.url();
    if (u.startsWith(BASE)) return req.continue();
    const L = 'node_modules/leaflet/dist/';
    if (u.includes('leaflet.css')) return req.respond({ status: 200, contentType: 'text/css', body: fs.readFileSync(L + 'leaflet.css') });
    if (u.includes('leaflet.js')) return req.respond({ status: 200, contentType: 'application/javascript', body: fs.readFileSync(L + 'leaflet.js') });
    if (u.includes('plotly')) return req.respond({ status: 200, contentType: 'application/javascript', body: fs.readFileSync('node_modules/plotly.js-dist-min/plotly.min.js') });
    return req.abort();
  });
}

await page.goto(BASE, { waitUntil: 'load' });
await wait(2000);
await page.evaluate(axeSrc);

async function axe(label) {
  const res = await page.evaluate(async o => await axe.run(document, o), AXE);
  console.log(`\n### axe [${label}] violaciones: ${res.violations.length}`);
  for (const v of res.violations) {
    console.log(`- ${v.id} (${v.impact}) [${v.tags.filter(t => /wcag\d{3}/.test(t)).join(',')}] nodos=${v.nodes.length} :: ${v.help}`);
    for (const n of v.nodes.slice(0, 2)) console.log('    ', n.target.join(' '), (n.any[0] || n.all[0] || n.none[0] || {}).message || '');
  }
}
const quien = () => page.evaluate(() => {
  const e = document.activeElement; if (!e || e === document.body) return 'BODY';
  const r = e.getBoundingClientRect(); const fuera = r.right <= 0 || r.left >= innerWidth || r.width === 0;
  return `${e.tagName.toLowerCase()}${e.id ? '#' + e.id : ''}${fuera ? ' (FUERA DE PANTALLA)' : ''}`;
});

await axe('Mapa');
await page.click('[data-view="calcular"]'); await wait(400);
await axe('Cálculo manual (vacío)');

await (await page.$('#file-input')).uploadFile(CSV); await wait(400);
await page.focus('#btn-calcular'); await page.keyboard.press('Enter');      // solo teclado
await page.waitForFunction(() => !document.getElementById('calc-result').classList.contains('hidden'), { timeout: 30000 });
await wait(1200);
console.log('\n### Foco tras calcular con Enter:', await quien());
const orden = []; for (let i = 0; i < 4; i++) { await page.keyboard.press('Tab'); orden.push(await quien()); }
console.log('### Siguientes 4 Tab:', orden.join(' -> '));
console.log('### Regiones aria-live / role=alert:', await page.evaluate(() => document.querySelectorAll('[aria-live],[role=alert],[role=status]').length));
console.log('### Opacidad de #file-input (0 = aro de foco invisible):', await page.evaluate(() => getComputedStyle(document.getElementById('file-input')).opacity));
await axe('Cálculo manual (con resultado)');

for (const v of ['estaciones', 'reportes']) { await page.click(`[data-view="${v}"]`); await wait(2500); await axe(v); }
await browser.close();
