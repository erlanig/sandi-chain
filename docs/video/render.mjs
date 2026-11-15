// Render film v2: node render.mjs [s04 s06 ...] [--force] [--no-final]
// Prasyarat: `python3 -m http.server 8765 --bind 127.0.0.1` dari docs/video.
// Motion blur sungguhan: tiap bingkai = rata-rata 4 sub-bingkai dalam rana 180 derajat (t, t+1/240, t+2/240, t+3/240),
// dirata-ratakan ffmpeg (tmix=frames=4, ambil tiap bingkai ke-4). Grading, vinyet, dan grain SEKALI di tahap sambung akhir.
import fs from 'node:fs';
import crypto from 'node:crypto';
import { spawn, execFileSync } from 'node:child_process';
import { launch } from './tools/cdp.mjs';

const ROOT = decodeURIComponent(new URL('.', import.meta.url).pathname);
const OUT = ROOT + 'out/';
const FPS = 30, SUB = 4, WORKERS = 6;
const tl = JSON.parse(fs.readFileSync(ROOT + 'timeline.json', 'utf8'));
const args = process.argv.slice(2), force = args.includes('--force');
const only = args.filter((a) => /^s\d\d$/.test(a));
fs.mkdirSync(OUT + 'scenes', { recursive: true });

const shared = ['film/lib.js', 'film/film.css', 'film/fonts.css', 'facts.json', 'assets/ui/rects.json'].map((f) => fs.readFileSync(ROOT + f)).join('');
// hash adegan: kode + bagian timeline milik adegan itu saja (relatif), supaya --atur-ulang hanya merender yang berubah
const sceneHash = (s, id) => crypto.createHash('sha256').update(shared + fs.readFileSync(`${ROOT}scenes/${id}.html`)
  + JSON.stringify({ d: s.duration, c: s.card, s: s.sentences.map((x) => [x.id, x.rel, x.slot, x.text]) })).digest('hex');

// perantara nyaris tanpa rugi; warna akhir ditentukan di tahap grading
const MID = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '6', '-pix_fmt', 'yuv444p',
  '-vf', `tmix=frames=${SUB},select='eq(mod(n\\,${SUB})\\,${SUB - 1})',setpts=N/(${FPS}*TB)`, '-r', String(FPS)];

async function worker(id, from, to, file) {
  const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS * SUB), '-c:v', 'png', '-i', '-', ...MID, file], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((ok, no) => ff.on('close', (c) => (c === 0 ? ok() : no(new Error('ffmpeg ' + c)))));
  const c = await launch();
  await c.send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
  const loaded = c.once('Page.loadEventFired');
  await c.send('Page.navigate', { url: `http://127.0.0.1:8765/scenes/${id}.html?render` });
  await loaded;
  for (let i = 0; i < 400 && !(await c.evaluate('!!window.__ready')); i++) await new Promise((r) => setTimeout(r, 50));
  for (let f = from; f < to; f++) {
    for (let j = 0; j < SUB; j++) {
      const t = f / FPS + j / (FPS * SUB * 2);   // rana 180 derajat
      await c.evaluate(`window.seek(${t.toFixed(6)})`);
      const r = await c.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true });
      const buf = Buffer.from(r.data, 'base64');
      if (!ff.stdin.write(buf)) await new Promise((ok) => ff.stdin.once('drain', ok));
    }
  }
  const errs = await c.evaluate('window.__errs || []');
  if (errs.length) console.log(id, 'galat adegan:', errs.slice(0, 2));
  ff.stdin.end();
  c.close();
  await done;
}

for (const s of tl.scenes) {
  const id = 's' + String(s.scene).padStart(2, '0');
  if (only.length && !only.includes(id)) continue;
  const h = sceneHash(s, id), hf = `${OUT}scenes/${id}.hash`, mp4 = `${OUT}scenes/${id}.mkv`;
  if (!force && fs.existsSync(mp4) && fs.existsSync(hf) && fs.readFileSync(hf, 'utf8') === h) { console.log(id, 'tidak berubah, dilewati'); continue; }
  const n = Math.round(s.duration * FPS);
  const per = Math.ceil(n / WORKERS);
  const t0 = Date.now();
  console.log(id, 'mulai', n, 'bingkai x', SUB, 'sub-bingkai');
  const parts = [];
  await Promise.all(Array.from({ length: WORKERS }, (_, w) => {
    const a = w * per, b = Math.min(n, a + per);
    if (a >= b) return null;
    const file = `${OUT}scenes/${id}_part${w}.mkv`; parts.push([w, file]);
    return worker(id, a, b, file);
  }));
  parts.sort((a, b) => a[0] - b[0]);
  fs.writeFileSync(`${OUT}scenes/${id}_list.txt`, parts.map(([, f]) => `file '${f.replace(/'/g, "'\\''")}'`).join('\n'));
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', `${OUT}scenes/${id}_list.txt`, '-c', 'copy', mp4]);
  parts.forEach(([, f]) => fs.unlinkSync(f));
  fs.writeFileSync(hf, h);
  console.log(id, n, 'bingkai', ((Date.now() - t0) / 1000).toFixed(0) + ' s');
}
if (args.includes('--no-final') || only.length) process.exit(0);

// ---- sambung + grading + vinyet + grain (sekali, sama untuk semua adegan) ----
export const GRADE = "curves=master='0/0 0.06/0.04 0.5/0.5 0.94/0.97 1/1',colorbalance=rs=-0.02:gs=0.02:bs=-0.01:rh=0.03:bh=-0.02";
const LOOK = `${GRADE},vignette=angle=PI/5,noise=alls=5:allf=t:all_seed=1729`;
const list = tl.scenes.map((s) => `file '${(OUT + 'scenes/s' + String(s.scene).padStart(2, '0') + '.mkv').replace(/'/g, "'\\''")}'`).join('\n');
fs.writeFileSync(OUT + 'scenes/all.txt', list);
const audio = args.find((a) => a.startsWith('--audio='))?.slice(8) ?? OUT + 'audio/sfx-mix.wav';
const target = args.find((a) => a.startsWith('--out='))?.slice(6) ?? OUT + 'master-sfx.mp4';
execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', OUT + 'scenes/all.txt', '-i', audio,
  '-map', '0:v', '-map', '1:a',
  '-vf', `${LOOK},scale=out_color_matrix=bt709:out_range=tv,format=yuv420p`,
  '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '14', '-pix_fmt', 'yuv420p', '-r', String(FPS),
  '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
  '-bsf:v', 'h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0',
  '-c:a', 'aac_at', '-aac_at_mode', 'cbr', '-b:a', '256k', '-ar', '48000', '-ac', '2', '-t', String(tl.total), '-movflags', '+faststart', target], { stdio: 'inherit' });
console.log('selesai:', target);
