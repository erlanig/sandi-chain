#!/usr/bin/env node
// Isi data demo untuk juri: dokumen fiktif di keempat tingkat klasifikasi, disposisi,
// revisi, pencabutan, akses sah, dan percobaan akses yang ditolak. Semua lewat API,
// jadi setiap aksi benar-benar tercatat di ledger dan memicu alert seperti pemakaian nyata.
//
// Prasyarat: jaringan Fabric, docker compose, `npm run enroll`, dan backend sudah jalan.
//   npm run seed                       # ke http://localhost:4000
//   npm run seed -- https://demo.example.go.id
//
// Aman dijalankan ulang: dokumen dengan nomor yang sudah ada tidak dibuat lagi, dan aktivitas
// (akses, penolakan) hanya dijalankan saat dokumen baru dibuat. Tambahkan --aktivitas untuk
// memaksa menambah aktivitas lagi (misalnya agar panel risiko kembali ramai sebelum demo).

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { PDFDocument, StandardFonts, rgb } from 'pdf-lib';

const args = process.argv.slice(2);
const BASE = (args.find((a) => /^https?:\/\//.test(a)) ?? 'http://localhost:4000').replace(/\/$/, '');
const API = BASE + '/api';
const FORCE_ACTIVITY = args.includes('--aktivitas');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const env = loadEnv(path.join(root, '.env'));
const seed = JSON.parse(fs.readFileSync(path.join(root, 'config/users.seed.json'), 'utf8'));
const PASSWORD = process.env.SEED_PASSWORD ?? seed.defaultPassword;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ------------------------------------------------------------------ data fiktif
const DOCS = [
  {
    key: 'renops', owner: 'letkol.arya', nomor: 'R/001/XI/2026', perihal: 'Rencana Operasi Latihan Gabungan', klasifikasi: 'SANGAT_RAHASIA',
    isi: ['Latihan gabungan dilaksanakan pada minggu ketiga November 2026 di daerah latihan yang telah ditentukan.',
      'Satuan pelaksana menyiapkan personel, alat komunikasi, dan logistik sesuai lampiran.',
      'Kesiapan dilaporkan paling lambat H-3 kepada pimpinan latihan.'],
  },
  {
    key: 'pamobvit', owner: 'letkol.arya', nomor: 'R/007/XI/2026', perihal: 'Rencana Pengamanan Objek Vital', klasifikasi: 'SANGAT_RAHASIA',
    isi: ['Pengamanan objek vital dilaksanakan bergiliran oleh tiga regu jaga.',
      'Pergantian regu pada pukul 06.00, 14.00, dan 22.00 WIB.', 'Rincian titik jaga terlampir dan hanya untuk penerima disposisi.'],
  },
  {
    key: 'lapintel', owner: 'mayor.dewi', nomor: 'R/045/XI/2026', perihal: 'Laporan Intelijen Mingguan', klasifikasi: 'RAHASIA',
    isi: ['Situasi wilayah selama sepekan terakhir secara umum kondusif.', 'Terdapat peningkatan aktivitas di dua titik pengamatan.',
      'Disarankan patroli tambahan pada akhir pekan.'],
  },
  {
    key: 'evalpam', owner: 'mayor.dewi', nomor: 'R/039/X/2026', perihal: 'Evaluasi Pengamanan Perbatasan Triwulan III', klasifikasi: 'RAHASIA',
    isi: ['Evaluasi mencakup kesiapan pos, komunikasi, dan logistik triwulan III.', 'Beberapa temuan sudah ditindaklanjuti.'],
  },
  {
    key: 'inventaris', owner: 'serka.budi', nomor: 'T/078/XI/2026', perihal: 'Daftar Inventaris Kendaraan Dinas', klasifikasi: 'TERBATAS',
    isi: ['Daftar kendaraan dinas per 1 November 2026.', 'Kondisi: 12 baik, 2 perlu perawatan ringan.'],
  },
  {
    key: 'logistik', owner: 'kapten.andi', nomor: 'T/071/X/2026', perihal: 'Rencana Kebutuhan Logistik Latihan', klasifikasi: 'TERBATAS',
    isi: ['Kebutuhan logistik latihan gabungan: ransum, bahan bakar, dan perlengkapan lapangan.', 'Pengajuan paling lambat akhir Oktober 2026.'],
  },
  {
    key: 'piket', owner: 'serka.budi', nomor: 'B/212/XI/2026', perihal: 'Jadwal Piket Markas November', klasifikasi: 'BIASA',
    isi: ['Jadwal piket markas bulan November 2026.', 'Pergantian piket setiap hari pukul 07.00 WIB.'],
  },
  {
    key: 'apel', owner: 'letkol.arya', nomor: 'B/215/XI/2026', perihal: 'Pengumuman Apel Gabungan', klasifikasi: 'BIASA',
    isi: ['Apel gabungan dilaksanakan Senin, 16 November 2026, pukul 07.30 WIB di lapangan markas.', 'Pakaian dinas lapangan.'],
  },
];

// ------------------------------------------------------------------ klien API
const sessions = {};
let pass = 0, warn = 0;
const ok = (cond, msg) => { console.log(`  ${cond ? '✓' : '!'} ${msg}`); cond ? pass++ : warn++; return cond; };
const step = (t) => console.log(`\n▸ ${t}`);

async function login(u) {
  const r = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: u, password: PASSWORD }) });
  if (!r.ok) throw new Error(`login ${u}: ${r.status} ${await r.text()}`);
  sessions[u] = r.headers.get('set-cookie').split(';')[0];
}
async function call(u, method, p, body) {
  const headers = { Cookie: sessions[u] };
  let payload;
  if (body instanceof FormData) payload = body;
  else if (body) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body); }
  const r = await fetch(API + p, { method, headers, body: payload });
  const type = r.headers.get('content-type') ?? '';
  const data = type.includes('json') ? await r.json() : Buffer.from(await r.arrayBuffer());
  return { status: r.status, data, headers: r.headers };
}
function form(file, name, fields = {}) {
  const fd = new FormData();
  fd.append('file', new Blob([file], { type: 'application/pdf' }), name);
  for (const [k, v] of Object.entries(fields)) fd.append(k, v);
  return fd;
}
// SIGNING_MODE=client: skrip ini menjadi perangkat tiap personel (kartu dibuka dengan PIN).
function openCard(u) {
  const file = path.join(root, env.CARDS_DIR ?? './cards', `${u}.card.json`);
  if (!fs.existsSync(file)) throw new Error(`Kartu ${file} tidak ada. Jalankan: SIGNING_MODE=client npm run enroll`);
  const c = JSON.parse(fs.readFileSync(file, 'utf8'));
  const kek = crypto.pbkdf2Sync(seed.defaultPin ?? '123456', Buffer.from(c.kdf.salt, 'base64'), c.kdf.iterations, 32, 'sha256');
  const ct = Buffer.from(c.ct, 'base64');
  const d = crypto.createDecipheriv('aes-256-gcm', kek, Buffer.from(c.iv, 'base64'));
  d.setAuthTag(ct.subarray(ct.length - 16));
  const pkcs8 = Buffer.concat([d.update(ct.subarray(0, ct.length - 16)), d.final()]);
  return crypto.createPrivateKey({ key: pkcs8, format: 'der', type: 'pkcs8' });
}
async function startDevice(u) {
  const info = await call(u, 'GET', '/sign/info');
  if (info.data?.mode !== 'client') return false;
  const key = openCard(u);
  const cookie = sessions[u];
  (async () => {
    for (;;) {
      const r = await fetch(`${API}/sign/next`, { headers: { Cookie: cookie } }).catch(() => null);
      if (!r || r.status === 401) return;
      if (r.status !== 200) continue;
      const { id, message } = await r.json();
      const signature = crypto.sign('sha256', Buffer.from(message, 'base64'), { key, dsaEncoding: 'ieee-p1363' }).toString('base64');
      await fetch(`${API}/sign/${id}`, { method: 'POST', headers: { Cookie: cookie, 'Content-Type': 'application/json' }, body: JSON.stringify({ signature }) });
    }
  })();
  return true;
}
async function makePdf(d, rev = 0) {
  const pdf = await PDFDocument.create();
  // tanggal tetap supaya berkas yang sama selalu menghasilkan hash yang sama (verifikasi saat dijalankan ulang)
  const tetap = new Date('2026-11-01T08:00:00+07:00');
  pdf.setTitle(`${d.nomor} ${d.perihal}`); pdf.setCreationDate(tetap); pdf.setModificationDate(tetap); pdf.setProducer('SANDI-Chain demo'); pdf.setCreator('SANDI-Chain demo');
  const page = pdf.addPage([595, 842]);
  const font = await pdf.embedFont(StandardFonts.Helvetica);
  const bold = await pdf.embedFont(StandardFonts.HelveticaBold);
  const ink = rgb(0.11, 0.13, 0.09);
  const label = d.klasifikasi.replace('_', ' ');
  page.drawText(label, { x: 297 - bold.widthOfTextAtSize(label, 13) / 2, y: 800, size: 13, font: bold, color: rgb(0.7, 0.1, 0.1) });
  page.drawText('DOKUMEN FIKTIF UNTUK DEMO SANDI-CHAIN', { x: 60, y: 760, size: 9, font, color: rgb(0.4, 0.42, 0.36) });
  page.drawText(`Nomor   : ${d.nomor}`, { x: 60, y: 730, size: 12, font, color: ink });
  page.drawText(`Perihal : ${d.perihal}${rev ? ` (revisi ${rev})` : ''}`, { x: 60, y: 710, size: 12, font: bold, color: ink });
  page.drawLine({ start: { x: 60, y: 694 }, end: { x: 535, y: 694 }, thickness: 1, color: ink });
  let y = 668;
  for (const line of [...d.isi, ...(rev ? [`Revisi ${rev}: jadwal disesuaikan dengan kesiapan satuan.`] : [])]) {
    for (const w of wrap(line, font, 11, 475)) { page.drawText(w, { x: 60, y, size: 11, font, color: ink }); y -= 17; }
    y -= 8;
  }
  page.drawText(label, { x: 297 - bold.widthOfTextAtSize(label, 13) / 2, y: 40, size: 13, font: bold, color: rgb(0.7, 0.1, 0.1) });
  return Buffer.from(await pdf.save({ useObjectStreams: false }));
}
function wrap(text, font, size, max) {
  const out = []; let cur = '';
  for (const w of text.split(' ')) {
    const t = cur ? cur + ' ' + w : w;
    if (font.widthOfTextAtSize(t, size) > max && cur) { out.push(cur); cur = w; } else cur = t;
  }
  return cur ? [...out, cur] : out;
}
async function retry(fn, n = 6) {
  for (let i = 0; ; i++) {
    const r = await fn();
    if (r.status !== 409 || i >= n) return r;
    await sleep(1500); // ledger masih mengonfirmasi transaksi sebelumnya
  }
}

// ------------------------------------------------------------------ jalankan
const health = await fetch(`${API}/health`).then((r) => r.ok).catch(() => false);
if (!health) die(`Backend tidak menjawab di ${API}/health. Jalankan backend dulu (lihat README bagian Menjalankan).`);

const PEOPLE = ['letkol.arya', 'mayor.dewi', 'kapten.andi', 'serka.budi', 'auditor.pam'];
step(`Login ${PEOPLE.length} personel ke ${BASE}`);
for (const u of PEOPLE) await login(u);
const client = (await Promise.all(PEOPLE.map(startDevice)))[0];
ok(true, `mode tanda tangan: ${client ? 'client (kartu dari backend/cards)' : 'server'}`);

step('Dokumen');
const ids = {};
const pdfs = {};
let created = 0;
for (const d of DOCS) {
  pdfs[d.key] = await makePdf(d);
  const mine = await call(d.owner, 'GET', '/documents');
  const found = Array.isArray(mine.data) ? mine.data.find((x) => x.nomor === d.nomor) : null;
  if (found) { ids[d.key] = found.docId; ok(true, `${d.nomor} sudah ada (${found.docId})`); continue; }
  const r = await retry(() => call(d.owner, 'POST', '/documents', form(pdfs[d.key], `${d.key}.pdf`, { nomor: d.nomor, perihal: d.perihal, klasifikasi: d.klasifikasi })));
  if (ok(r.status === 201, `${d.owner} mendaftarkan ${d.nomor} ${d.klasifikasi} -> ${r.status} ${r.data.docId ?? r.data.message ?? ''}`)) { ids[d.key] = r.data.docId; created++; }
}
const ready = DOCS.every((d) => ids[d.key]);
if (!ready) die('Sebagian dokumen gagal dibuat. Periksa log backend, lalu jalankan ulang (yang sudah ada dilewati).');

async function dispose(owner, key, to, catatan) {
  const det = await call(owner, 'GET', `/documents/${ids[key]}`);
  if ((det.data.recipients ?? []).includes(to)) return ok(true, `disposisi ${key} -> ${to} sudah ada`);
  const r = await retry(() => call(owner, 'POST', `/documents/${ids[key]}/disposition`, { recipient: to, catatan }));
  return ok(r.status === 200, `${owner} mendisposisikan ${DOCS.find((d) => d.key === key).nomor} kepada ${to} -> ${r.status}`);
}

let grantTx = null;
if (created || FORCE_ACTIVITY) {
  step('Alur kerja normal');
  // kapten.andi belum didisposisi: ditolak dulu (need-to-know), lalu boleh setelah disposisi
  const renopsNow = (await call('letkol.arya', 'GET', `/documents/${ids.renops}`)).data;
  if (!(renopsNow.recipients ?? []).includes('kapten.andi')) {
    const pre = await call('kapten.andi', 'GET', `/documents/${ids.renops}/view`);
    ok(pre.status === 403, `kapten.andi membuka R/001 sebelum disposisi -> ${pre.status} (tercatat)`);
  }
  await dispose('letkol.arya', 'renops', 'kapten.andi', 'Pelajari dan siapkan paparan');
  await dispose('letkol.arya', 'pamobvit', 'kapten.andi', 'Untuk koordinasi regu jaga');
  for (let i = 0; i < 2; i++) {
    const v = await retry(() => call('kapten.andi', 'GET', `/documents/${ids.renops}/view`));
    if (ok(v.status === 200, `kapten.andi membuka R/001 -> ${v.status}`)) grantTx = v.headers.get('x-access-tx');
  }
  const vk = await call('kapten.andi', 'POST', `/documents/${ids.renops}/verify`, form(pdfs.renops, 'salinan.pdf'));
  ok(vk.data.authentic === true, `kapten.andi memverifikasi salinan asli -> ${vk.data.message ?? vk.status}`);
  const palsu = Buffer.from(pdfs.renops); palsu[palsu.indexOf('minggu ketiga') + 2] ^= 0x01;
  const vp = await call('kapten.andi', 'POST', `/documents/${ids.renops}/verify`, form(palsu, 'salinan-beredar.pdf'));
  ok(vp.data.authentic === false, `salinan beredar diubah 1 bit -> ${vp.data.message ?? vp.status}`);
  if ((renopsNow.version ?? 1) < 2) {
    const rev1 = await makePdf(DOCS[0], 1);
    const rev = await retry(() => call('letkol.arya', 'POST', `/documents/${ids.renops}/versions`, form(rev1, 'renops-rev1.pdf')));
    ok(rev.status === 201, `letkol.arya merevisi R/001 -> v${rev.data.version ?? '?'}`);
  }
  for (const [u, k] of [['mayor.dewi', 'lapintel'], ['letkol.arya', 'lapintel'], ['mayor.dewi', 'evalpam'], ['kapten.andi', 'logistik'], ['serka.budi', 'inventaris'], ['serka.budi', 'logistik'], ['letkol.arya', 'apel'], ['serka.budi', 'piket']]) {
    const v = await retry(() => call(u, 'GET', `/documents/${ids[k]}/view`));
    ok(v.status === 200, `${u} membuka ${DOCS.find((d) => d.key === k).nomor} -> ${v.status}`);
  }
  if (!(await call('mayor.dewi', 'GET', `/documents/${ids.evalpam}`)).data.revoked) {
    const rv = await retry(() => call('mayor.dewi', 'POST', `/documents/${ids.evalpam}/revoke`, { alasan: 'Digantikan evaluasi triwulan IV' }));
    ok(rv.status === 200, `mayor.dewi mencabut R/039/X/2026 -> ${rv.status}`);
  }

  step('Percobaan akses yang ditolak (bahan alert dan panel risiko)');
  const md = await call('mayor.dewi', 'GET', `/documents/${ids.renops}/view`);
  ok(md.status === 403, `mayor.dewi (RAHASIA) membuka dokumen SANGAT RAHASIA -> ${md.status}`);
  // serka.budi (TERBATAS) menyisir dokumen di atas haknya dalam beberapa menit: memicu
  // "Penolakan beruntun" dan "Menyisir banyak dokumen" di mesin risiko
  for (const k of ['lapintel', 'renops', 'evalpam', 'pamobvit', 'lapintel']) {
    const r = await call('serka.budi', 'GET', `/documents/${ids[k]}/view`);
    ok(r.status === 403, `serka.budi membuka ${DOCS.find((d) => d.key === k).nomor} -> ${r.status}`);
    await sleep(400);
  }
  const rb = await call('serka.budi', 'POST', '/documents', form(pdfs.lapintel, 'coba.pdf', { nomor: 'X/999/XI/2026', perihal: 'Percobaan', klasifikasi: 'RAHASIA' }));
  ok(rb.status === 403, `serka.budi mendaftarkan dokumen RAHASIA -> ${rb.status}`);
} else {
  console.log('\n(aktivitas dilewati: dokumen sudah ada. Tambahkan --aktivitas untuk menambah aktivitas baru.)');
}

step('Ringkasan untuk auditor');
await sleep(3000);
const alerts = await call('auditor.pam', 'GET', '/alerts');
const count = Array.isArray(alerts.data) ? alerts.data.reduce((m, a) => ((m[a.type] = (m[a.type] ?? 0) + 1), m), {}) : {};
ok(Array.isArray(alerts.data), `alert: ${Object.entries(count).map(([k, v]) => `${k} ${v}`).join(', ') || 'belum ada'}`);
const risk = await call('auditor.pam', 'GET', '/forensics/risk');
const top = risk.data?.actors?.filter((a) => a.score > 0).map((a) => `${a.actor} ${a.score} ${a.level}`) ?? [];
ok(risk.status === 200, `risiko personel: ${top.join(', ') || 'belum ada'}`);

console.log('\nDokumen demo:');
for (const d of DOCS) console.log(`  ${d.nomor.padEnd(15)} ${d.klasifikasi.padEnd(15)} ${d.owner.padEnd(12)} ${ids[d.key]}  ${d.perihal}`);
if (grantTx) console.log(`\ntxId akses kapten.andi ke R/001 (coba di halaman Telusuri): ${grantTx.slice(0, 16)}`);
console.log(`\n${pass} langkah berhasil${warn ? `, ${warn} perlu dicek` : ''}.`);
process.exit(warn ? 1 : 0);

function die(m) { console.error('\n' + m); process.exit(1); }
function loadEnv(file) {
  if (!fs.existsSync(file)) return {};
  return Object.fromEntries(fs.readFileSync(file, 'utf8').split('\n').filter((l) => /^[A-Z0-9_]+=/.test(l)).map((l) => [l.split('=')[0], l.slice(l.indexOf('=') + 1)]));
}
