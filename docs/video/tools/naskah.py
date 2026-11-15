"""Naskah rekaman untuk tim: out/naskah-rekaman.md + out/naskah-rekaman.html (dicetak ke PDF A4 oleh tools/pdf.mjs).
Pakai: python3 -I tools/naskah.py && node tools/pdf.mjs out/naskah-rekaman.html out/naskah-rekaman.pdf"""
import json, pathlib, html, re
ROOT = pathlib.Path(__file__).resolve().parent.parent
tl = json.loads((ROOT / 'timeline.json').read_text())
lines = {l[0]: l for l in json.loads((ROOT / 'tools/narration.json').read_text())}
NAMA = {1: 'Cold open: Kebocoran', 2: 'Masalah', 3: 'Kelahiran', 4: 'Cegah', 5: 'Deteksi', 6: 'Telusuri', 7: 'Buktikan', 8: 'Kelayakan', 9: 'Bukti', 10: 'Penutup'}
tc = lambda x: f'{int(x // 60)}:{x % 60:05.2f}'
total = tl['total']
rows = []
for sc in tl['scenes']:
    for s in sc['sentences']:
        _, _, rec, tts, note = lines[s['id']]
        rows.append({'id': s['id'], 'scene': sc['scene'], 'in': tc(s['start']), 'out': tc(s['end']), 'slot': s['slot'], 'rec': rec, 'note': note})

GAYA = ('Narator dokumenter, bukan pembaca berita. Suara rendah dan tenang, tempo sedang, jeda dipakai sebagai tenaga. '
        'Tidak berteriak, tidak dramatis berlebihan, tidak tersenyum. Kalimat pendek diucapkan tegas dan berhenti penuh.')
TANDA = [('**tebal**', 'kata yang ditekan'), ('/', 'jeda pendek (napas kecil)'), ('//', 'jeda panjang (sekitar 1 detik)')]
LAFAL = [('SANDI-Chain', 'san-di cheyn'), ('blockchain', 'blok-cheyn'), ('chaincode', 'cheyn-kod'), ('ledger', 'le-jer'), ('NRP', 'en-er-pe'),
         ('PDF', 'pe-de-ef'), ('CI', 'si-ai'), ('SIEM', 'sim'), ('Vault', 'volt')]
SPEK = [
 'Pakai ruangan kecil yang banyak kain: lemari baju, atau kamar dengan kasur dan gorden. Matikan kipas dan AC. Ponsel mode pesawat.',
 'Pakai mikrofon USB, atau ponsel dengan aplikasi perekam yang bisa menyimpan WAV atau "lossless".',
 'Jarak mulut ke mikrofon 15 sampai 20 cm, sedikit menyamping supaya huruf "p" dan "b" tidak meletup.',
 'Pengaturan: 48 kHz, 24 bit, mono. Puncak suara sekitar -12 dBFS (jarum tidak pernah menyentuh merah).',
 'Rekam 2 sampai 3 take per kalimat. Diam 1 detik sebelum dan sesudah bicara.',
 'Satu kalimat satu berkas. Nama berkas: ID kalimat, lalu nomor take. Contoh: S07_t1.wav, S07_t2.wav.',
 'Simpan semua berkas di folder docs/video/vo/raw/.',
 'Sambil merekam, tonton out/guide-teleprompter.mp4 dan pakai headphone, supaya suara efek dan suara panduan tidak ikut terekam.',
 'Usahakan tiap kalimat selesai di dalam slotnya (kolom "Slot"). Kalau lebih panjang tidak apa-apa: film akan disesuaikan otomatis.',
]
SELESAI = ['Jalankan: python3 -I docs/video/tools/vo.py', 'Hasil: docs/video/out/pasukan-bima-sandi-chain.mp4 dan .srt yang selaras dengan suara.',
           'Take yang dipakai adalah take terakhir tiap kalimat. Untuk memilih take lain, tulis di docs/video/vo/pilihan.json, contoh: {"S07": 2}.']

# ---------- Markdown ----------
md = ['# Naskah rekaman: film SANDI-Chain', '', '**PASUKAN BIMA · Kartika Cyber Hackathon 2026**', '',
      f'Durasi film {tc(total)} ({total:.1f} detik) · {len(rows)} berkas rekaman · suara laki-laki.', '',
      'Film ini tidak memuat suara manusia. Tiap kalimat punya **slot**: ruang waktu di film untuk kalimat itu. '
      'Kolom "Masuk" adalah saat mulai bicara.', '', '## Gaya bicara', '', GAYA, '', '## Tanda di naskah', '']
md += [f'- `{a}` : {b}' for a, b in TANDA] + ['', '## Pelafalan', '', '| Tertulis | Diucapkan |', '|---|---|'] + [f'| {a} | {b} |' for a, b in LAFAL]
md += ['', '## Cara merekam', ''] + [f'{i}. {s}' for i, s in enumerate(SPEK, 1)] + ['', '## Setelah selesai merekam', ''] + [f'{i}. {s}' for i, s in enumerate(SELESAI, 1)]
md += ['', '## Naskah', '', '| ID | Adegan | Masuk | Keluar | Slot | Teks rekaman | Catatan |', '|---|---|---|---|---|---|---|']
for r in rows:
    md.append(f"| {r['id']} | {r['scene']} {NAMA[r['scene']]} | {r['in']} | {r['out']} | {r['slot']:.2f} s | {r['rec']} | {r['note']} |")
md += ['', f'Slot dihitung dari trek panduan: durasi `say -v Damayanti -r 150` × 1,18 + 0,35 detik. Trek panduan hanya acuan tempo dan tidak ada di film.', '']
(ROOT / 'out/naskah-rekaman.md').write_text('\n'.join(md))

# ---------- HTML untuk PDF A4 ----------
def mark(rec):
    t = html.escape(rec)
    t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    t = t.replace(' // ', ' <span class="p2">//</span> ').replace(' / ', ' <span class="p1">/</span> ')
    return t
tr = ''.join(f"<tr><td class='id'>{r['id']}</td><td class='tc'>{r['in']}<br><span>{r['out']}</span></td><td class='sl'>{r['slot']:.1f} s</td>"
             f"<td class='tx'>{mark(r['rec'])}</td><td class='nt'>{html.escape(r['note'])}</td></tr>"
             + ('' ) for r in rows)
# pemisah adegan
body, last = [], None
for r in rows:
    if r['scene'] != last:
        body.append(f"<tr class='sc'><td colspan='5'>Adegan {r['scene']} · {NAMA[r['scene']]}</td></tr>"); last = r['scene']
    body.append(f"<tr><td class='id'>{r['id']}</td><td class='tc'>{r['in']}<br><span>{r['out']}</span></td><td class='sl'>{r['slot']:.1f} s</td>"
                f"<td class='tx'>{mark(r['rec'])}</td><td class='nt'>{html.escape(r['note'])}</td></tr>")
page = f"""<!doctype html><html lang="id"><head><meta charset="utf-8"><title>Naskah rekaman SANDI-Chain</title>
<link rel="stylesheet" href="../film/fonts.css">
<style>
@page {{ size: A4; margin: 16mm 14mm 16mm 14mm; }}
* {{ box-sizing: border-box; }}
body {{ font: 400 10.5pt/1.45 'Plus Jakarta Sans', sans-serif; color: #1b2016; margin: 0; }}
h1 {{ font: 700 20pt/1.1 'Plus Jakarta Sans'; margin: 0 0 2mm; }}
.sub {{ font: 600 10pt/1.3 'Plus Jakarta Sans'; color: #46562a; letter-spacing: .04em; margin-bottom: 4mm; }}
h2 {{ font: 700 12pt/1.2 'Plus Jakarta Sans'; margin: 6mm 0 2mm; padding-bottom: 1mm; border-bottom: 1.5pt solid #1b2016; break-after: avoid; }}
p {{ margin: 0 0 2mm; }} ol {{ margin: 0; padding-left: 5mm; }} li {{ margin-bottom: 1.2mm; }}
.two {{ display: flex; gap: 8mm; }} .two > div {{ flex: 1; }}
table {{ border-collapse: collapse; width: 100%; }}
.kv td {{ padding: 1mm 2mm 1mm 0; vertical-align: top; }} .kv td:first-child {{ font-weight: 700; white-space: nowrap; width: 30mm; }}
.kv code, .mono {{ font-family: 'IBM Plex Mono', monospace; font-size: 9.5pt; }}
.ns {{ margin-top: 2mm; }} .ns th {{ text-align: left; font: 700 8.5pt/1.2 'Plus Jakarta Sans'; text-transform: uppercase; letter-spacing: .06em; color: #46562a; padding: 1.5mm 2mm; border-bottom: 1.5pt solid #1b2016; }}
.ns thead {{ display: table-header-group; }}
.ns td {{ padding: 2.6mm 2mm; border-bottom: .5pt solid #b9bdb0; vertical-align: top; }}
.ns tr {{ break-inside: avoid; }}
.ns .id {{ font: 500 11pt/1.3 'IBM Plex Mono'; white-space: nowrap; width: 15mm; }}
.ns .tc {{ font: 500 9.5pt/1.35 'IBM Plex Mono'; white-space: nowrap; width: 19mm; }} .ns .tc span {{ color: #7a8070; }}
.ns .sl {{ font: 500 9.5pt/1.35 'IBM Plex Mono'; white-space: nowrap; width: 14mm; }}
.ns .tx {{ font: 500 12.5pt/1.5 'Plus Jakarta Sans'; }} .ns .tx b {{ font-weight: 700; background: #e9edd3; padding: 0 1mm; border-radius: 1mm; }}
.ns .nt {{ font: 400 9pt/1.35 'Plus Jakarta Sans'; color: #555b4a; width: 33mm; font-style: italic; }}
.p1, .p2 {{ font-family: 'IBM Plex Mono'; color: #b02a22; font-weight: 500; }}
.ns .sc td {{ font: 700 9pt/1.2 'Plus Jakarta Sans'; text-transform: uppercase; letter-spacing: .08em; background: #1b2016; color: #f3f4f0; padding: 1.6mm 2mm; border: 0; break-after: avoid; }}
.foot {{ margin-top: 4mm; font-size: 8.5pt; color: #555b4a; }}
</style></head><body>
<h1>Naskah rekaman: film SANDI-Chain</h1>
<div class="sub">PASUKAN BIMA · KARTIKA CYBER HACKATHON 2026 · durasi {tc(total)} · {len(rows)} berkas · suara laki-laki</div>
<p>Film ini tidak memuat suara manusia. Tiap kalimat punya <b>slot</b>: ruang waktu di film untuk kalimat itu. Kolom "Masuk" adalah saat mulai bicara.</p>
<div class="two"><div>
<h2>Gaya bicara</h2><p>{GAYA}</p>
<h2>Tanda di naskah</h2><table class="kv">{''.join(f"<tr><td><code>{html.escape(a)}</code></td><td>{b}</td></tr>" for a, b in TANDA)}</table>
</div><div>
<h2>Pelafalan</h2><table class="kv">{''.join(f"<tr><td>{a}</td><td class='mono'>{b}</td></tr>" for a, b in LAFAL)}</table>
</div></div>
<h2>Cara merekam</h2><ol>{''.join(f'<li>{html.escape(s)}</li>' for s in SPEK)}</ol>
<h2>Setelah selesai merekam</h2><ol>{''.join(f'<li>{html.escape(s)}</li>' for s in SELESAI)}</ol>
<h2 style="break-before: page">Naskah</h2>
<table class="ns"><thead><tr><th>ID</th><th>Masuk<br>Keluar</th><th>Slot</th><th>Teks rekaman</th><th>Catatan</th></tr></thead><tbody>{''.join(body)}</tbody></table>
<div class="foot">Slot dihitung dari trek panduan: durasi <span class="mono">say -v Damayanti -r 150</span> × 1,18 + 0,35 detik. Trek panduan hanya acuan tempo dan tidak ada di film.</div>
</body></html>"""
(ROOT / 'out/naskah-rekaman.html').write_text(page)
print(len(rows), 'kalimat; total', tc(total))
