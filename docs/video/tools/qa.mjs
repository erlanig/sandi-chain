// QA v2: (1) determinisme: 5 bingkai acak per adegan dirender dua kali dengan urutan berbeda, hash PNG dibandingkan.
//        (2) tata letak: tiap 0,5 detik, kotak teks yang terlihat dicek terhadap margin aman (termasuk bilah letterbox) dan tumpukan antar teks.
//        (3) ukuran teks: ukuran tampil (setelah transformasi) minimal 28 px (mono) / 34 px (lainnya).
//        (4) teleprompter: tiap kalimat terlihat >= 1,5 s sebelum slotnya; hitung mundur berakhir tepat di awal slot (+-1 bingkai).
// Pakai: node tools/qa.mjs [s04 ...]  -> out/qa/qa.json
import fs from 'node:fs';
import crypto from 'node:crypto';
import { launch } from './cdp.mjs';
const ROOT = decodeURIComponent(new URL('..', import.meta.url).pathname);
const tl = JSON.parse(fs.readFileSync(ROOT + 'timeline.json', 'utf8'));
fs.mkdirSync(ROOT + 'out/qa', { recursive: true });
let seed = 11; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const report = { determinism: [], layout: [], size: [], teleprompter: [], errors: [] };

// Teks properti (isi kertas, tangkapan UI) dan teks yang sengaja diburamkan/diredupkan tidak dihitung.
const LAYOUT = `(() => {
  const st = document.getElementById('stage'); const out = { layout: [], size: [] };
  const lb = parseFloat(document.querySelector('.bar-t').style.height) || 0;
  const vis = (e) => { for (let n = e; n && n !== st; n = n.parentElement) { const cs = getComputedStyle(n); if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity < 0.5 || /blur\\((?!0)/.test(cs.filter)) return false; } return true; };
  // tinggi area isi tiap font pada 100 px (tanpa transformasi), untuk menghitung ukuran tampil dari tinggi kotak
  const ratio = {}; const probe = (ff, fw) => { const k = ff + fw; if (!ratio[k]) { const p = document.createElement('span'); p.textContent = 'Hg'; p.style.cssText = 'position:absolute;left:-9999px;top:0;font-size:100px;line-height:1;font-family:' + ff + ';font-weight:' + fw; document.body.appendChild(p); const r = document.createRange(); r.selectNodeContents(p.firstChild); ratio[k] = r.getClientRects()[0].height / 100; p.remove(); } return ratio[k]; };
  const walker = document.createTreeWalker(st, NodeFilter.SHOW_TEXT);
  const boxes = [];
  for (let n; (n = walker.nextNode()); ) {
    if (!n.textContent.trim()) continue;
    const e = n.parentElement; if (!vis(e) || e.closest('.shot, .paper, .page, .mini, .bar-t, .cell')) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    const cs = getComputedStyle(e); const fs = parseFloat(cs.fontSize);
    for (const b of r.getClientRects()) {
      if (b.width < 2) continue;
      // bagian yang tertutup mask (teks sedang masuk) diabaikan: potong dengan kotak .wm bila ada
      const m = e.closest('.wm'); let y0 = b.top, y1 = b.bottom;
      if (m) { const mr = m.getBoundingClientRect(); y0 = Math.max(y0, mr.top); y1 = Math.min(y1, mr.bottom); if (y1 - y0 < b.height * 0.6) continue; }
      boxes.push({ text: n.textContent.trim().slice(0, 40), x0: b.left, y0, x1: b.right, y1, fs, mono: /Mono/.test(cs.fontFamily), shown: b.height / probe(cs.fontFamily, cs.fontWeight), el: e, card: !!e.closest('.card') });
    }
  }
  const M = { x0: 114, x1: 1806, y0: lb > 100 ? lb + 36 : 90, y1: lb > 100 ? 1080 - lb - 36 : 990 };   // margin aman 120/96 (40 di dalam letterbox), toleransi 6 px untuk perspektif
  for (const b of boxes) {
    if (b.x0 >= 1920 || b.x1 <= 0 || b.y0 >= 1080 || b.y1 <= 0) continue;        // sepenuhnya di luar bingkai (belum masuk shot)
    if (b.x0 < M.x0 || b.x1 > M.x1 || b.y0 < M.y0 || b.y1 > M.y1) out.layout.push({ kind: 'margin', text: b.text, box: [b.x0, b.y0, b.x1, b.y1].map(Math.round) });
    const min = b.mono ? 28 : 34;
    if (b.shown < min - 1.5) out.size.push({ text: b.text, shown: +b.shown.toFixed(1), min });
  }
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const a = boxes[i], b = boxes[j]; if (a.el === b.el || a.el.contains(b.el) || b.el.contains(a.el)) continue;
    if (a.el.parentElement === b.el.parentElement) continue;                 // saudara dalam alur yang sama: kotak pembatasnya (miring/leading) bisa bersinggungan, glifnya tidak
    const ox = Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0), oy = Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0);
    // irisan tipis antar kotak pembatas teks miring bukan tumpukan: minimal 25% dari kotak yang lebih kecil
    const small = Math.min((a.x1 - a.x0) * (a.y1 - a.y0), (b.x1 - b.x0) * (b.y1 - b.y0));
    if (ox > 3 && oy > 3 && ox * oy > 0.25 * small) out.layout.push({ kind: 'overlap', a: a.text, b: b.text });
  }
  return out;
})()`;

const ONLY = process.argv.slice(2).filter((a) => /^s\d\d$/.test(a));
for (const s of tl.scenes) {
  const id = 's' + String(s.scene).padStart(2, '0');
  if (ONLY.length && !ONLY.includes(id)) continue;
  const c = await launch();
  await c.send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
  const loaded = c.once('Page.loadEventFired');
  await c.send('Page.navigate', { url: `http://127.0.0.1:8765/scenes/${id}.html?render` });
  await loaded;
  for (let i = 0; i < 400 && !(await c.evaluate('!!window.__ready || !!window.__bootErr')); i++) await new Promise((r) => setTimeout(r, 50));
  const pngs = {};
  const shot = async (t) => {
    await c.evaluate(`window.seek(${t})`);
    const r = await c.send('Page.captureScreenshot', { format: 'png' });
    const b = Buffer.from(r.data, 'base64'); const h = crypto.createHash('sha256').update(b).digest('hex');
    if (pngs[t] && pngs[t].h !== h) { fs.writeFileSync(`${ROOT}out/qa/det_${id}_${t}_a.png`, pngs[t].b); fs.writeFileSync(`${ROOT}out/qa/det_${id}_${t}_b.png`, b); }
    pngs[t] = { h, b };
    return h;
  };
  const ts = Array.from({ length: 5 }, () => +(rnd() * s.duration).toFixed(3));
  const a = []; for (const t of ts) a.push(await shot(t));
  const b = []; for (const t of [...ts].reverse()) b.unshift(await shot(t));
  ts.forEach((t, i) => report.determinism.push({ scene: s.scene, t, same: a[i] === b[i] }));
  const seen = new Set();
  for (let t = 0; t <= s.duration; t += 0.5) {
    await c.evaluate(`window.seek(${t})`);
    const r = await c.evaluate(LAYOUT);
    for (const [k, list] of [['layout', r.layout], ['size', r.size]]) for (const p of list) {
      const key = k + JSON.stringify({ ...p, box: undefined, shown: undefined });
      if (seen.has(key)) continue; seen.add(key);
      report[k].push({ scene: s.scene, t, ...p });
    }
  }
  const errs = await c.evaluate('window.__errs || []'); if (errs.length) report.errors.push({ scene: s.scene, errs: errs.slice(0, 3) });
  c.close();
  console.log(id, 'det', a.every((x, i) => x === b[i]) ? 'OK' : 'BEDA', '| tata letak', report.layout.filter((l) => l.scene === s.scene).length, '| ukuran', report.size.filter((l) => l.scene === s.scene).length);
}

// ---- teleprompter ----
if (!ONLY.length) {
  const c = await launch();
  const loaded = c.once('Page.loadEventFired');
  await c.send('Page.navigate', { url: 'http://127.0.0.1:8765/tools/teleprompter.html' });
  await loaded;
  for (let i = 0; i < 200 && !(await c.evaluate('!!window.__ready')); i++) await new Promise((r) => setTimeout(r, 50));
  const res = await c.evaluate(`(() => {
    const tl = ${JSON.stringify(tl.scenes.flatMap((x) => x.sentences.map((s) => ({ id: s.id, start: s.start }))))};
    const F = 1 / 30, out = [];
    for (const s of tl) {
      // kapan kalimat pertama kali terlihat (sebagai kalimat berjalan atau "berikutnya")
      let first = null;
      for (let t = 0; t <= s.start + 1e-6; t += F) { const st = window.state(t); if ((st.cur && st.cur.id === s.id) || st.next.some((n) => n.id === s.id)) { first = t; break; } }
      // hitung mundur: bingkai terakhir sebelum slot masih menunjuk ke slot ini, dan bingkai awal slot sudah tidak
      const f0 = Math.round(s.start * 30);
      const before = window.state((f0 - 1) / 30), at = window.state(f0 / 30);
      const cdOk = before.up && before.up.id === s.id && before.cd != null && before.cd <= F + 1e-6 && (!at.up || at.up.id !== s.id) && at.active && at.cur.id === s.id;
      out.push({ id: s.id, lead: first == null ? null : +(s.start - first).toFixed(3), leadOk: first != null && s.start - first >= 1.5 - 1e-6, countdownOk: !!cdOk });
    }
    return out;
  })()`);
  report.teleprompter = res; c.close();
  console.log('teleprompter: muncul >= 1,5 s', res.filter((r) => r.leadOk).length + '/' + res.length, '| hitung mundur tepat', res.filter((r) => r.countdownOk).length + '/' + res.length);
}
const prev = ONLY.length && fs.existsSync(ROOT + 'out/qa/qa.json') ? JSON.parse(fs.readFileSync(ROOT + 'out/qa/qa.json', 'utf8')) : null;
if (prev) { const sc = ONLY.map((x) => +x.slice(1)); for (const k of ['determinism', 'layout', 'size', 'errors']) report[k] = [...prev[k].filter((r) => !sc.includes(r.scene)), ...report[k]]; report.teleprompter = prev.teleprompter; }
fs.writeFileSync(ROOT + 'out/qa/qa.json', JSON.stringify(report, null, 1));
