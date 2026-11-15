// out/guide-teleprompter.mp4: film yang sama (diperkecil ke 1528x860) + pita teleprompter 220 px di bawah.
// Audio: efek -6 dB + trek panduan Damayanti (puncak -12 dBFS) sebagai acuan tempo. Bukan master.
// Pakai: node tools/teleprompter.mjs   (butuh out/master-sfx.mp4, out/audio/sfx-mix.wav, out/audio/guide-track.wav)
import fs from 'node:fs';
import { spawn, execFileSync } from 'node:child_process';
import { launch } from './cdp.mjs';
const ROOT = decodeURIComponent(new URL('..', import.meta.url).pathname);
const OUT = ROOT + 'out/';
const tl = JSON.parse(fs.readFileSync(ROOT + 'timeline.json', 'utf8'));
const FPS = 30, n = Math.round(tl.total * FPS), WORKERS = 4, per = Math.ceil(n / WORKERS);
async function worker(w) {
  const a = w * per, b = Math.min(n, a + per), file = `${OUT}scenes/tele_part${w}.mkv`;
  const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '10', '-pix_fmt', 'yuv420p', '-r', String(FPS), file], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((ok, no) => ff.on('close', (c) => (c === 0 ? ok() : no(new Error('ffmpeg ' + c)))));
  const c = await launch();
  await c.send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 220, deviceScaleFactor: 1, mobile: false });
  const loaded = c.once('Page.loadEventFired');
  await c.send('Page.navigate', { url: 'http://127.0.0.1:8765/tools/teleprompter.html' });
  await loaded;
  for (let i = 0; i < 200 && !(await c.evaluate('!!window.__ready')); i++) await new Promise((r) => setTimeout(r, 50));
  for (let f = a; f < b; f++) {
    await c.evaluate(`window.seek(${(f / FPS).toFixed(6)})`);
    const r = await c.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true });
    if (!ff.stdin.write(Buffer.from(r.data, 'base64'))) await new Promise((ok) => ff.stdin.once('drain', ok));
  }
  ff.stdin.end(); c.close(); await done;
  return file;
}
const parts = await Promise.all(Array.from({ length: WORKERS }, (_, w) => worker(w)));
fs.writeFileSync(OUT + 'scenes/tele.txt', parts.map((f) => `file '${f}'`).join('\n'));
execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', OUT + 'scenes/tele.txt', '-c', 'copy', OUT + 'scenes/tele-strip.mkv']);
parts.forEach((f) => fs.unlinkSync(f));
execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', OUT + 'master-sfx.mp4', '-i', OUT + 'scenes/tele-strip.mkv', '-i', OUT + 'audio/sfx-mix.wav', '-i', OUT + 'audio/guide-track.wav',
  '-filter_complex', `color=c=black:s=1920x1080:r=${FPS}[bg];[0:v]scale=1528:860:flags=lanczos[v];[bg][v]overlay=196:0:shortest=1[a];[a][1:v]overlay=0:860[out];` +
    `[2:a]volume=-6dB[s];[3:a]aformat=channel_layouts=stereo[g];[s][g]amix=inputs=2:normalize=0:duration=first[ao]`,
  '-map', '[out]', '-map', '[ao]', '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', String(FPS),
  '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
  '-bsf:v', 'h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0',
  '-c:a', 'aac_at', '-aac_at_mode', 'cbr', '-b:a', '256k', '-ar', '48000', '-ac', '2', '-t', String(tl.total), '-movflags', '+faststart', OUT + 'guide-teleprompter.mp4'], { stdio: 'inherit' });
console.log('selesai:', OUT + 'guide-teleprompter.mp4');
