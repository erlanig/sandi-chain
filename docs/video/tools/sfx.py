"""Desain suara film (tanpa narasi, tanpa musik): semua lapisan disintesis numpy, deterministik ber-seed, stereo.
Pakai: python3 -I tools/sfx.py  -> out/audio/sfx-mix.wav (48 kHz stereo, -26 LUFS, true peak <= -6 dBTP)
Sumber: out/audio/cues.json (tools/cues.mjs) + timeline.json. Level di tabel brief = level relatif sebelum normalisasi."""
import json, pathlib, subprocess, wave, sys
import site, sys
if site.getusersitepackages() not in sys.path: sys.path.append(site.getusersitepackages())   # agar jalan juga dengan python3 -I
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 48000
tl = json.loads((ROOT / 'timeline.json').read_text())
cues = json.loads((ROOT / 'out/audio/cues.json').read_text())
TOTAL = tl['total']
N = int(round(TOTAL * SR))
rng = np.random.default_rng(1729)
db = lambda x: 10 ** (x / 20)
tt = lambda d: np.arange(int(d * SR)) / SR

def fft_band(x, lo=None, hi=None, soft=0.25):
    """Filter lolos-pita lewat FFT dengan tepi halus (kosinus)."""
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); g = np.ones_like(f)
    if hi: g *= np.clip((hi * (1 + soft) - f) / (hi * soft), 0, 1) ** 2
    if lo: g *= np.clip((f - lo * (1 - soft)) / (lo * soft), 0, 1) ** 2
    return np.fft.irfft(X * g, len(x))
def env(n, att=0.002, dec=0.1):
    t = np.arange(n) / SR
    return np.minimum(1, t / att) * np.exp(-t / dec)
def norm(x, peak_db):
    return x / (np.abs(x).max() + 1e-12) * db(peak_db)

# ---------- generator ----------
def sub(f0=42.0):
    t = tt(1.9)
    body = np.sin(2 * np.pi * f0 * t + 0.6 * np.exp(-t / 0.05)) * np.minimum(1, t / 0.004) * np.exp(-t / 0.55)
    click = fft_band(rng.standard_normal(len(t)), 600, 3500) * env(len(t), 0.0005, 0.004) * 0.5
    return body + click
def paper():
    n = int(0.12 * SR); return fft_band(rng.standard_normal(n), 1000, 4000) * env(n, 0.004, 0.035)
def stamp(f0=70.0):
    t = tt(0.25)
    return np.sin(2 * np.pi * f0 * t) * env(len(t), 0.003, 0.07) + 0.8 * fft_band(rng.standard_normal(len(t)), None, 400) * env(len(t), 0.001, 0.035) * 3
def key():
    t = tt(0.015); f = 3000 * (1 + 0.12 * (rng.random() - 0.5))          # variasi nada ber-seed
    return np.sin(2 * np.pi * f * t) * env(len(t), 0.0004, 0.0025)
def tick():
    t = tt(0.012); return np.sin(2 * np.pi * 2400 * t) * env(len(t), 0.0005, 0.003)
def lock():
    t = tt(0.12); return np.sin(2 * np.pi * 95 * t) * env(len(t), 0.002, 0.03) + 0.3 * np.sin(2 * np.pi * 190 * t) * env(len(t), 0.001, 0.015)
def release():
    a = tick() * 0.8; g = np.zeros(int(0.07 * SR)); return np.concatenate([a, g, tick() * 0.6])
def tone(f, d=0.12):
    t = tt(d); e = np.minimum(1, t / 0.012) * np.minimum(1, (d - t) / 0.04); return np.sin(2 * np.pi * f * t) * e
def alert():
    return np.concatenate([tone(880), np.zeros(int(0.04 * SR)), tone(660)])
def ring():
    t = tt(0.4); return np.sin(2 * np.pi * 1760 * t) * np.minimum(1, t / 0.003) * np.exp(-t / 0.11)
def air():
    n = int(0.6 * SR); x = rng.standard_normal(n); out = np.zeros(n); seg = 2048
    t = np.arange(n) / n
    for i in range(0, n, seg // 2):                                       # pita menyapu 300 Hz -> 2 kHz
        fc = 300 * (2000 / 300) ** (min(1, (i + seg / 2) / n)); w = x[i:i + seg]
        if len(w) < 64: break
        out[i:i + len(w)] += fft_band(w * np.hanning(len(w)), fc * 0.7, fc * 1.4)
    return out * np.sin(np.pi * t) ** 1.5

GEN = {'sub': (sub, -14), 'sub1': (lambda: sub(46), -17), 'sub2': (lambda: sub(42), -17), 'sub3': (lambda: sub(38), -16), 'sub4': (lambda: sub(34), -15),
       'paper': (paper, -24), 'stamp': (stamp, -16), 'stamp2': (lambda: stamp(58), -16), 'key': (key, -28), 'tick': (tick, -26), 'lock': (lock, -20),
       'release': (release, -24), 'alert': (alert, -22), 'alert1': (lambda: tone(660, 0.1), -26), 'ring': (ring, -30), 'air': (air, -30)}

hits = np.zeros((N + SR, 2)); bed = np.zeros((N + SR, 2))
def place(buf, x, t, pan):
    th = (0.7 * pan + 1) * np.pi / 4                                       # equal-power, pan dibatasi 70%
    i = int(round(t * SR)); x = x[: len(buf) - i]
    buf[i:i + len(x), 0] += x * np.cos(th) * np.sqrt(2); buf[i:i + len(x), 1] += x * np.sin(th) * np.sqrt(2)

airs = [q for q in cues if q['type'] == 'air']
assert len(airs) <= 6, f"'udara' dipakai {len(airs)} kali (maks 6)"
for q in cues:
    if q['type'] == 'drone': continue
    g, level = GEN[q['type']]
    place(hits, norm(g(), level + q.get('gain', 0)), q['t'], q.get('pan', 0))

# room tone: noise cokelat lolos-rendah 180 Hz, napas lambat 0,05 Hz, sepanjang film
t_all = np.arange(N + SR) / SR
for ch in range(2):
    brown = np.cumsum(rng.standard_normal(N + SR)); brown -= np.linspace(brown[0], brown[-1], len(brown))
    r = fft_band(brown, 20, 180) * (1 + 0.35 * np.sin(2 * np.pi * 0.05 * t_all + ch * 0.9))
    bed[:, ch] += r / np.sqrt(np.mean(r ** 2)) * db(-48)
# drone ruang: dua sinus 55 dan 82,4 Hz dengan beat lambat, hanya di cold open dan penutup, naik/turun 3 s
for q in cues:
    if q['type'] != 'drone': continue
    end = min(q['sceneEnd'] + (0.5 if q['sceneEnd'] >= TOTAL - 0.01 else 0), TOTAL + 0.5)
    d = end - q['t']; t = tt(d)
    x = np.sin(2 * np.pi * 55 * t) * (0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t)) + 0.7 * np.sin(2 * np.pi * 82.4 * t + 1.1) * (0.75 + 0.25 * np.sin(2 * np.pi * 0.07 * t + 2))
    x = fft_band(x + 0.15 * np.sin(2 * np.pi * 55.4 * t), None, 140)
    e = np.minimum(1, t / 3.0) * np.minimum(1, np.maximum(0, d - t) / 3.0)
    x = x * e; x = x / np.sqrt(np.mean(x ** 2) + 1e-12) * db(-36)
    for ch in range(2): place(bed, x * (1 if ch == 0 else 0.92), q['t'], -0.25 if ch == 0 else 0.25)
# room tone habis 0,5 s setelah gambar: fade di ujung
fade = np.clip((TOTAL + 0.5 - t_all) / 0.5, 0, 1); bed *= fade[:, None]; hits *= fade[:, None]

out = ROOT / 'out/audio'
def write(p, x):
    x = np.clip(x, -1, 1); d = np.round(x * (2 ** 23 - 1)).astype(np.int32)
    b = (d.astype('<i4').view(np.uint8).reshape(-1, 4)[:, :3]).tobytes()   # 24 bit
    with wave.open(str(p), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(3); w.setframerate(SR); w.writeframes(b)
def measure(p):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(p), '-af', 'loudnorm=I=-26:TP=-6:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = json.loads(r[r.rfind('{'):r.rfind('}') + 1]); return float(m['input_i']), float(m['input_tp'])

# normalisasi: -26 LUFS terintegrasi, true peak <= -6 dBTP. Kalau puncak terlalu tinggi, transien diturunkan relatif terhadap bed.
a, tmp = 1.0, out / 'sfx-tmp.wav'
for it in range(14):
    mix = bed + a * hits
    write(tmp, mix); I, TP = measure(tmp)
    g = db(-26 - I); tp = TP + (-26 - I)
    print(f'iter {it}: transien x{a:.2f}  I={I:.1f} LUFS  TP setelah gain={tp:.1f} dBTP')
    if tp <= -6.2: break
    a *= db(-(tp + 6.4) * 0.8 - 0.3)
final = (bed + a * hits) * g
write(out / 'sfx-mix.wav', final[: N + SR // 2])
tmp.unlink()
I, TP = measure(out / 'sfx-mix.wav')
json.dump({'lufs': I, 'truePeak': TP, 'transientScale': round(a, 3), 'cues': len(cues), 'air': len(airs)}, open(out / 'sfx-mix.json', 'w'), indent=1)
print(f'sfx-mix.wav: {I:.1f} LUFS, true peak {TP:.1f} dBTP, {len(cues)} cue')
assert abs(I + 26) <= 1 and TP <= -6, 'target loudness tidak tercapai'
