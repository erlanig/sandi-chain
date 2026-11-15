// Ambil still dari adegan untuk pemeriksaan: node tools/still.mjs s01 1.5 4 9 [--out dir] [--sheet] [--every 1]
// --sheet: gabungkan ke satu lembar (Pillow). --every N: satu still tiap N detik.
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
import { launch } from './cdp.mjs';
const ROOT = decodeURIComponent(new URL('..', import.meta.url).pathname);
const args = process.argv.slice(2);
const scene = args.shift();
let out = ROOT + 'out/stills';
const oi = args.indexOf('--out'); if (oi >= 0) { out = args[oi + 1]; args.splice(oi, 2); }
let every = 0; const ei = args.indexOf('--every'); if (ei >= 0) { every = +args[ei + 1]; args.splice(ei, 2); }
const sheet = args.includes('--sheet'); let times = args.filter((a) => a !== '--sheet').map(Number);
fs.mkdirSync(out, { recursive: true });
const c = await launch();
await c.send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
const loaded = c.once('Page.loadEventFired');
await c.send('Page.navigate', { url: `http://127.0.0.1:8765/scenes/${scene}.html?render` });
await loaded;
for (let i = 0; i < 200 && !(await c.evaluate('!!window.__ready || !!window.__bootErr')); i++) await new Promise((r) => setTimeout(r, 50));
const be = await c.evaluate('window.__bootErr || null'); if (be) { console.log(scene, 'GAGAL BOOT:', be.split('\n').slice(0, 3).join(' | ')); c.close(); process.exit(1); }
const dur = await c.evaluate('window.__duration');
if (every) for (let t = 0.5; t < dur; t += every) times.push(+t.toFixed(2));
const files = [];
for (const t of times.length ? times : [0]) {
  await c.evaluate(`window.seek(${t})`);
  const r = await c.send('Page.captureScreenshot', { format: 'png' });
  const f = `${out}/${scene}_${t.toFixed(2).padStart(6, '0')}.png`;
  fs.writeFileSync(f, Buffer.from(r.data, 'base64')); files.push(f);
}
const errs = await c.evaluate('window.__errs || []');
c.close();
console.log(scene, 'durasi', dur, files.length, 'still', errs.length ? errs.slice(0, 3) : '');
if (sheet) {
  const py = `import sys\nfrom PIL import Image, ImageDraw\nfs=sys.argv[2:]\nW=640;H=360;cols=3\nrows=(len(fs)+cols-1)//cols\nS=Image.new('RGB',(cols*W,rows*(H+28)),'#222')\nd=ImageDraw.Draw(S)\nfor i,f in enumerate(fs):\n  im=Image.open(f).convert('RGB').resize((W,H));x=(i%cols)*W;y=(i//cols)*(H+28);S.paste(im,(x,y+28));d.text((x+8,y+6),f.split('_')[-1],fill='#fff')\nS.save(sys.argv[1])`;
  execFileSync('python3', ['-c', py, `${out}/${scene}_sheet.png`, ...files]);
  console.log(`${out}/${scene}_sheet.png`);
}
