"""Trek panduan Damayanti (acuan tempo, BUKAN bagian master): tiap klip diletakkan di awal slotnya, puncak -12 dBFS.
Pakai: python3 -I tools/guide_track.py -> out/audio/guide-track.wav"""
import json, pathlib, wave
import site, sys
if site.getusersitepackages() not in sys.path: sys.path.append(site.getusersitepackages())
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 48000
tl = json.loads((ROOT / 'timeline.json').read_text())
N = int(round(tl['total'] * SR)) + SR // 2
x = np.zeros(N)
for sc in tl['scenes']:
    for s in sc['sentences']:
        with wave.open(str(ROOT / f"out/audio/guide/{s['id']}.wav")) as w:
            a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
        i = int(round(s['start'] * SR)); a = a[: N - i]; x[i:i + len(a)] += a
x = x / np.abs(x).max() * 10 ** (-12 / 20)
with wave.open(str(ROOT / 'out/audio/guide-track.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes())
print('guide-track.wav', round(N / SR, 2), 's, puncak -12 dBFS')
