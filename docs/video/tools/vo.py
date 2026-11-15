"""Masukkan rekaman suara tim ke film.
Pakai (dari mana saja):
  python3 -I docs/video/tools/vo.py                 # bawaan = --atur-ulang
  python3 -I docs/video/tools/vo.py --pas           # suara diletakkan di awal slot yang ada; film tidak dirender ulang
  python3 -I docs/video/tools/vo.py --atur-ulang    # slot dihitung ulang dari durasi take, adegan yang berubah dirender ulang
Pilihan: --raw <folder> (bawaan vo/raw), --out <berkas.mp4>, --dry (hanya laporan, tidak menulis apa pun)

Take: vo/raw/S07_t1.wav, S07_t2.wav, ... Dipakai take TERAKHIR, kecuali vo/pilihan.json menyebut lain, contoh {"S07": 2}.
Rantai suara: potong hening, highpass 80 Hz, de-noise ringan (afftdn nr=10), de-ess ringan, kompresor 2,5:1,
lalu loudnorm dua-pass -16 LUFS / -1,5 dBTP atas seluruh trek. Efek diturunkan 6 dB selama ada suara (attack 80 ms, release 400 ms)."""
import json, pathlib, re, subprocess, sys, wave
import site, sys
if site.getusersitepackages() not in sys.path: sys.path.append(site.getusersitepackages())   # agar jalan juga dengan python3 -I
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 48000
args = sys.argv[1:]
def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default
MODE = 'pas' if '--pas' in args else 'atur-ulang'
DRY = '--dry' in args
RAW = pathlib.Path(opt('--raw', ROOT / 'vo/raw')).resolve()
OUT = pathlib.Path(opt('--out', ROOT / 'out/pasukan-bima-sandi-chain.mp4')).resolve()
WORK = ROOT / 'out/audio/vo'; WORK.mkdir(parents=True, exist_ok=True)
run = lambda cmd, **k: subprocess.run(cmd, check=True, **k)
db = lambda x: 10 ** (x / 20)

ids = [l[0] for l in json.loads((ROOT / 'tools/narration.json').read_text())]
pick_f = ROOT / 'vo/pilihan.json'
pick = json.loads(pick_f.read_text()) if pick_f.exists() else {}
takes = {}
for f in sorted(RAW.glob('*')):
    m = re.fullmatch(r'(S\d\d[a-d]?)_t(\d+)\.(wav|WAV|m4a|aiff|aif|flac|mp3)', f.name)
    if m: takes.setdefault(m.group(1), {})[int(m.group(2))] = f
missing = [i for i in ids if i not in takes]
if missing:
    sys.exit(f'Belum ada rekaman untuk: {", ".join(missing)}\nSimpan sebagai {RAW}/S07_t1.wav dan seterusnya (lihat out/naskah-rekaman.pdf).')

CLEAN = ('silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,areverse,'
         'silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse,'
         'highpass=f=80,afftdn=nr=10:nf=-40,deesser=i=0.35:m=0.5:f=0.5,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=140:makeup=2')
def read(p):
    with wave.open(str(p)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
        return a if w.getnchannels() == 1 else a.reshape(-1, w.getnchannels()).mean(1)
dur, clip, chosen = {}, {}, {}
for i in ids:
    n = int(pick.get(i, max(takes[i]))); src = takes[i][n]; chosen[i] = src.name
    dst = WORK / f'{i}.wav'
    run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-ac', '1', '-ar', str(SR), '-af', CLEAN, '-c:a', 'pcm_s16le', str(dst)])
    clip[i] = read(dst); dur[i] = round(len(clip[i]) / SR, 3)

tl = json.loads((ROOT / 'timeline.json').read_text())
slots = {s['id']: s for sc in tl['scenes'] for s in sc['sentences']}
print(f'mode: --{MODE}   take: {RAW}')
print(f"{'ID':5} {'take':14} {'durasi':>7} {'slot':>7} {'selisih':>8}")
over = []
for i in ids:
    d = dur[i] - slots[i]['slot']
    if d > 0: over.append((i, d))
    print(f"{i:5} {chosen[i]:14} {dur[i]:7.2f} {slots[i]['slot']:7.2f} {d:+8.2f}{'  LEBIH PANJANG DARI SLOT' if d > 0 else ''}")

if MODE == 'atur-ulang':
    new_total = tl['total'] + sum((round((dur[i] + 0.35) * 30) / 30) - slots[i]['slot'] for i in ids)
    print(f"\nslot baru = durasi take + 0,35 s; durasi film {tl['total']:.2f} s -> {new_total:.2f} s ({int(new_total // 60)}:{new_total % 60:05.2f})")
    if not 220 <= new_total <= 255: print('PERINGATAN: durasi baru di luar 3:40 - 4:15. Pertimbangkan merekam ulang kalimat yang terlalu panjang/pendek.')
    if DRY: sys.exit(0)
    (ROOT / 'vo/durations.json').write_text(json.dumps(dur, indent=1))
    try:
        run([sys.executable, '-I', str(ROOT / 'tools/timeline.py')])          # timeline.json ditulis ulang dari take asli
    except subprocess.CalledProcessError:
        (ROOT / 'vo/durations.json').unlink(); raise
    run(['node', str(ROOT / 'render.mjs'), '--no-final'], cwd=ROOT)           # hanya adegan yang berubah
    run(['node', str(ROOT / 'tools/cues.mjs')], cwd=ROOT)
    run([sys.executable, '-I', str(ROOT / 'tools/sfx.py')])
    run([sys.executable, '-I', str(ROOT / 'tools/srt.py')])
    tl = json.loads((ROOT / 'timeline.json').read_text())
    slots = {s['id']: s for sc in tl['scenes'] for s in sc['sentences']}
else:
    if over: print('\nKalimat yang melewati slot (suara akan menimpa awal visual berikutnya): ' + ', '.join(f'{i} +{d:.2f} s' for i, d in over))
    if DRY: sys.exit(0)

# ---- trek suara: tiap kalimat di awal slotnya ----
N = int(round(tl['total'] * SR)) + SR // 2
voice = np.zeros(N)
for i in ids:
    a = clip[i]; k = int(round(slots[i]['start'] * SR)); a = a[: N - k]; voice[k:k + len(a)] += a
def write(p, x, ch=1):
    x = np.clip(x, -1, 1); d = (x * 32767).astype(np.int16)
    with wave.open(str(p), 'wb') as w:
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR); w.writeframes(d.tobytes())
write(WORK / 'voice-raw.wav', voice)
LN = 'loudnorm=I=-16:TP=-1.5:LRA=11'
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(WORK / 'voice-raw.wav'), '-af', LN + ':print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
m = json.loads(r[r.rfind('{'):r.rfind('}') + 1])
ln2 = f"{LN}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true"
run(['ffmpeg', '-v', 'error', '-y', '-i', str(WORK / 'voice-raw.wav'), '-af', ln2, '-ar', str(SR), '-c:a', 'pcm_s16le', str(WORK / 'voice.wav')])
voice = read(WORK / 'voice.wav')[:N]; voice = np.pad(voice, (0, N - len(voice)))

# ---- ducking: efek -6 dB selama ada suara, attack 80 ms, release 400 ms ----
with wave.open(str(ROOT / 'out/audio/sfx-mix.wav')) as w:
    raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.uint8).reshape(-1, 3)
    sfx = ((raw[:, 0].astype(np.int32) | (raw[:, 1].astype(np.int32) << 8) | (raw[:, 2].astype(np.int8).astype(np.int32) << 16)) / 2 ** 23).reshape(-1, 2)
sfx = np.pad(sfx, ((0, max(0, N - len(sfx))), (0, 0)))[:N]
win = int(0.02 * SR)
rms = np.sqrt(np.convolve(voice ** 2, np.ones(win) / win, mode='same'))
gate = (rms > db(-45)).astype(np.float64)
g = np.zeros(N); aa, ar = 1 - np.exp(-1 / (0.08 * SR)), 1 - np.exp(-1 / (0.4 * SR)); acc = 0.0
for k in range(N):                                    # satu-kutub: naik (attack) dan turun (release)
    acc += (gate[k] - acc) * (aa if gate[k] > acc else ar); g[k] = acc
duck = db(-6 * g)
mix = sfx * duck[:, None] + voice[:, None]
write(WORK / 'final-mix.wav', mix.reshape(-1), ch=2)
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(WORK / 'final-mix.wav'), '-af', 'loudnorm=print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
fm = json.loads(r[r.rfind('{'):r.rfind('}') + 1])
# koreksi akhir (hanya menurunkan): mix total -16 LUFS, true peak <= -1,5 dBTP
g_db = min(-16 - float(fm['input_i']), -1.6 - float(fm['input_tp']), 0.0)
if g_db < 0:
    mix = mix * db(g_db); write(WORK / 'final-mix.wav', mix.reshape(-1), ch=2)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(WORK / 'final-mix.wav'), '-af', 'loudnorm=print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    fm = json.loads(r[r.rfind('{'):r.rfind('}') + 1])
print(f"\nmix akhir: {fm['input_i']} LUFS, true peak {fm['input_tp']} dBTP (koreksi {g_db:+.1f} dB)")

if MODE == 'atur-ulang':
    run(['node', str(ROOT / 'render.mjs'), f'--audio={WORK / "final-mix.wav"}', f'--out={OUT}'], cwd=ROOT)
else:   # gambar tidak berubah: salin aliran video master, ganti audionya
    run(['ffmpeg', '-v', 'error', '-y', '-i', str(ROOT / 'out/master-sfx.mp4'), '-i', str(WORK / 'final-mix.wav'), '-map', '0:v', '-map', '1:a',
         '-c:v', 'copy', '-c:a', 'aac_at', '-aac_at_mode', 'cbr', '-b:a', '256k', '-ar', '48000', '-ac', '2', '-t', f"{tl['total']:.4f}", '-movflags', '+faststart', str(OUT)])
json.dump({'mode': MODE, 'takes': chosen, 'durations': dur, 'over': over, 'lufs': fm['input_i'], 'truePeak': fm['input_tp']}, open(WORK / 'vo-report.json', 'w'), indent=1)
print('selesai:', OUT)
