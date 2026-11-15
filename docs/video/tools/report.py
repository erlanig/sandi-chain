"""Susun out/QA-report.md dari hasil ukur (ffprobe, loudness, qa.json, contrast.json, facts.json, timeline.json) + catatan penilai (tools/qa-notes.md).
Pakai: python3 -I tools/report.py"""
import json, pathlib, subprocess, re, datetime
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'out'
J = lambda p: json.loads((ROOT / p).read_text())
tl, facts, qa, con, sfx = J('timeline.json'), J('facts.json'), J('out/qa/qa.json'), J('out/qa/contrast.json'), J('out/audio/sfx-mix.json')
sh = lambda *c: subprocess.run(c, capture_output=True, text=True)
tc = lambda x: f'{int(x // 60)}:{x % 60:05.2f}'
NAMA = {1: 'Cold open: Kebocoran', 2: 'Masalah', 3: 'Kelahiran', 4: 'Cegah (+ kartu bab 01)', 5: 'Deteksi (+ kartu bab 02)', 6: 'Telusuri (+ kartu bab 03)', 7: 'Buktikan (+ kartu bab 04)', 8: 'Kelayakan', 9: 'Bukti', 10: 'Penutup'}

def probe(f):
    r = json.loads(sh('ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(OUT / f)).stdout)
    v = next(s for s in r['streams'] if s['codec_type'] == 'video'); a = next(s for s in r['streams'] if s['codec_type'] == 'audio')
    return v, a, r['format']
def loud(f):
    e = sh('ffmpeg', '-hide_banner', '-i', str(OUT / f), '-map', '0:a', '-af', 'loudnorm=print_format=json', '-f', 'null', '-').stderr
    m = json.loads(e[e.rfind('{'):e.rfind('}') + 1]); return float(m['input_i']), float(m['input_tp'])
def silences(f):
    e = sh('ffmpeg', '-hide_banner', '-i', str(OUT / f), '-map', '0:a', '-af', 'silencedetect=noise=-60dB:d=0.5', '-f', 'null', '-').stderr
    return re.findall(r'silence_start: ([\d.]+)', e)

L = ['# QA report: film SANDI-Chain v2 (tanpa narasi)', '', f'Dibuat {datetime.datetime.now().strftime("%d %B %Y %H:%M")} · fakta diukur {facts["measuredAt"]}', '']
# ---- berkas ----
L += ['## 1. Berkas', '', '| Berkas | Video | Audio | Durasi | Ukuran |', '|---|---|---|---|---|']
ok_all = []
for f in ['master-sfx.mp4', 'guide-teleprompter.mp4']:
    v, a, fm = probe(f)
    L.append(f"| `{f}` | {v['codec_name']} {v.get('profile','')} {v['width']}x{v['height']} {v['r_frame_rate']} fps {v['pix_fmt']} · primaries {v.get('color_primaries')} / trc {v.get('color_transfer')} / matrix {v.get('color_space')} "
             f"| {a['codec_name']} {a['sample_rate']} Hz {a['channels']} ch {int(a.get('bit_rate', 0)) // 1000} kbps | {tc(float(fm['duration']))} | {int(fm['size']) / 1e6:.1f} MB |")
    if f == 'master-sfx.mp4':
        ok_all = [v['width'] == 1920, v['height'] == 1080, v['r_frame_rate'] == '30/1', v['codec_name'] == 'h264', v.get('profile') == 'High', v['pix_fmt'] == 'yuv420p',
                  v.get('color_primaries') == 'bt709', v.get('color_transfer') == 'bt709', v.get('color_space') == 'bt709', a['codec_name'] == 'aac', a['sample_rate'] == '48000', a['channels'] == 2]
L += ['', f"Pemeriksaan `ffprobe` master (1920x1080, 30 fps konstan, H.264 High, yuv420p, tag bt709 lengkap, AAC 48 kHz stereo): **{'LULUS' if all(ok_all) else 'GAGAL'}**.", '']
others = ['naskah-rekaman.md', 'naskah-rekaman.pdf', 'pasukan-bima-sandi-chain.srt', 'contact-sheet.png']
L += ['Berkas lain: ' + ', '.join(f"`{f}`{'' if (OUT / f).exists() else ' (BELUM ADA)'}" for f in others) + '.', '']
# ---- durasi ----
L += ['## 2. Durasi', '', f"Total **{tc(tl['total'])}** ({tl['total']:.2f} s; batas brief 3:40 sampai 4:15).", '', '| Adegan | Mulai | Selesai | Durasi |', '|---|---|---|---|']
L += [f"| {s['scene']}. {NAMA[s['scene']]} | {tc(s['start'])} | {tc(s['end'])} | {s['duration']:.2f} s |" for s in tl['scenes']]
L += ['', '## 3. Slot tiap kalimat', '', f"Aturan: {tl['slotRule']} (trek panduan `say -v Damayanti -r 150`).", '', '| ID | Masuk | Keluar | Slot | Trek panduan | Sumber slot |', '|---|---|---|---|---|---|']
for s in tl['scenes']:
    for x in s['sentences']: L.append(f"| {x['id']} | {tc(x['start'])} | {tc(x['end'])} | {x['slot']:.2f} s | {x['guide']:.2f} s | {x['source']} |")
# ---- fakta ----
L += ['', '## 4. Angka terukur dan sumbernya', '', '| Fakta | Nilai | Perintah / sumber | Hasil |', '|---|---|---|---|']
for k, lab in [('backendTests', 'Tes backend lulus'), ('chaincodeTests', 'Tes chaincode lulus'), ('ciJobs', 'Pekerjaan CI hijau (PR #2)')]:
    f = facts[k]; L.append(f"| {lab} | **{f['value']}** | `{f['cmd']}` | {f['result']} |")
L.append(f"| SHA-256 berkas contoh | `{facts['docSha256']['value'][:16]}…` | `{facts['docSha256']['cmd']}` | 64 karakter heksadesimal |")
L.append(f"| SHA-256 salinan 1 bit | `{facts['copySha256']['value'][:16]}…` | {facts['copySha256']['cmd']} | **{facts['copySha256']['diffChars']} dari 64** karakter berbeda |")
L.append(f"| Rantai 4 blok | 4 hash asli + 3 hash berubah | {facts['chain']['cmd']} | isi blok 2 diubah: hash blok 2, 3, 4 berubah |")
L.append(f"| Jendela bukti KeyGuard | {facts['keyguardWindowSec']['value']} detik | {facts['keyguardWindowSec']['source']} | |")
L.append(f"| Aturan risiko | {facts['rules']['value']} | {facts['rules']['source']} | {', '.join(facts['rules']['names'])} |")
L += ['', '### Berasal dari data simulasi (berlabel DATA SIMULASI di layar)', '',
      f"- Adegan 5: tangkapan tab Risiko personel (skor {facts['risk']['serka.budi'][0]} {facts['risk']['serka.budi'][1]} dan {facts['risk']['kapten.andi'][0]} {facts['risk']['kapten.andi'][1]}, chip bukti txId). Sumber: {facts['risk']['source']}.",
      f"- Adegan 6: halaman PDF ber-watermark, kode transaksi `{facts['grantTx']['value'][:16]}`, dan halaman Telusuri. Sumber: {facts['grantTx']['source']}.",
      '- Adegan 1, 2, 4, 7: nama personel, nomor dokumen, baris log, dan isi blok adalah contoh fiktif (repo menyebut semua nama fiktif).', '']
# ---- QA otomatis ----
det = qa['determinism']; bad = [d for d in det if not d['same']]
L += ['## 5. QA otomatis', '', f"- **Determinisme:** {len(det) - len(bad)}/{len(det)} bingkai (5 acak per adegan, dirender dua kali dengan urutan berbeda) menghasilkan hash PNG identik." + (f" Berbeda: {bad}" if bad else '')]
if qa['errors']: L.append(f"- **Galat adegan:** {qa['errors']}")
else: L.append('- **Galat JavaScript adegan:** tidak ada.')
tp = qa['teleprompter']
L.append(f"- **Teleprompter:** {sum(r['leadOk'] for r in tp)}/{len(tp)} kalimat terlihat ≥ 1,5 s sebelum slotnya (terkecil {min(r['lead'] for r in tp):.2f} s); hitung mundur berakhir tepat di awal slot pada {sum(r['countdownOk'] for r in tp)}/{len(tp)} kalimat.")
lay = qa['layout']; mar = [l for l in lay if l['kind'] == 'margin']; ov = [l for l in lay if l['kind'] == 'overlap']
L += [f"- **Tata letak:** {len(mar)} kotak teks di luar margin aman, {len(ov)} pasangan teks bertumpuk (rincian dan disposisi di bawah).", f"- **Ukuran teks:** {len(qa['size'])} temuan di bawah minimum (rincian di bawah).", '']
if mar: L += ['| Adegan | t | Teks | Kotak (x0,y0,x1,y1) |', '|---|---|---|---|'] + [f"| {l['scene']} | {l['t']} | {l['text']} | {l['box']} |" for l in mar[:40]] + ['']
if ov: L += ['| Adegan | t | Teks A | Teks B |', '|---|---|---|---|'] + [f"| {l['scene']} | {l['t']} | {l['a']} | {l['b']} |" for l in ov[:40]] + ['']
if qa['size']: L += ['| Adegan | t | Teks | Tampil | Minimum |', '|---|---|---|---|---|'] + [f"| {l['scene']} | {l['t']} | {l['text']} | {l['shown']} px | {l['min']} px |" for l in qa['size'][:40]] + ['']
# ---- kontras ----
L += ['## 6. Kontras setelah grading', '', f"Filter grading: `{con['grade']}`", '', '| Pasangan | Sebelum | Sesudah | Minimum | |', '|---|---|---|---|---|']
L += [f"| {p['pair']}{' (teks besar)' if p['largeText'] else ''} | {p['before']} | **{p['after']}** | {p['min']} | {'lulus' if p['ok'] else 'DI BAWAH'} |" for p in con['pairs']]
# ---- audio ----
I, TP = loud('master-sfx.mp4'); sil = silences('master-sfx.mp4')
L += ['', '## 7. Audio', '', f"- Master efek (diukur dari `master-sfx.mp4`): **{I:.1f} LUFS** terintegrasi (target -26 ±1), true peak **{TP:.1f} dBTP** (batas -6). {'LULUS' if abs(I + 26) <= 1 and TP <= -6 else 'GAGAL'}.",
      f"- WAV sebelum AAC: {sfx['lufs']:.1f} LUFS, {sfx['truePeak']:.1f} dBTP; {sfx['cues']} cue; 'udara' dipakai {sfx['air']} kali (maks 6); skala transien {sfx['transientScale']}.",
      f"- `silencedetect` (-60 dB, ≥ 0,5 s): {len(sil)} rentang hening" + (' (room tone mengisi seluruh film, termasuk slot suara).' if not sil else f": {sil}"),
      '- Tidak ada suara manusia, musik, atau melodi di master. Trek panduan Damayanti hanya ada di `guide-teleprompter.mp4`.', '']
notes = ROOT / 'tools/qa-notes.md'
if notes.exists(): L += [notes.read_text().rstrip(), '']
(OUT / 'QA-report.md').write_text('\n'.join(L))
print('QA-report.md', len(L), 'baris;', 'ffprobe', all(ok_all), '| LUFS', I, 'TP', TP)
