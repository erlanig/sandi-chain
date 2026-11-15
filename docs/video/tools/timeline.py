"""Hitung slot rekaman dan tulis timeline.json.
slot = durasi trek panduan (say -v Damayanti -r 150) x 1,18 + 0,35 detik  (brief v2 bagian 8)
Kalau vo/durations.json ada (ditulis tools/vo.py --atur-ulang), slot dihitung dari take asli: durasi + 0,35.
Pakai: python3 -I tools/timeline.py"""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
FPS = 30
fr = lambda x: round(x * FPS) / FPS            # semua batas jatuh tepat di bingkai
lines = json.loads((ROOT / 'tools/narration.json').read_text())
guide = json.loads((ROOT / 'out/audio/durations.json').read_text())['durations']
vo_f = ROOT / 'vo/durations.json'
vo = json.loads(vo_f.read_text()) if vo_f.exists() else {}
def slot(sid):
    return fr(vo[sid] + 0.35) if sid in vo else fr(guide[sid] * 1.18 + 0.35)

# beat visual di luar slot: lead (sebelum kalimat pertama), gap (antar kalimat), tail (setelah kalimat terakhir)
BEAT = {
 1: dict(lead=1.6, gap=0.3, tail=0.4),      # lead >= 1,5 s: kalimat pertama sempat tampil di teleprompter
 2: dict(lead=0.5, gap=0.4, tail=0.4),      # tail: cut ke hitam 8 bingkai
 3: dict(lead=0.4, gap=0.3, tail=0.4),
 4: dict(lead=0.8, gap=0.3, tail=0.3),      # lead adegan 4-7: pra-gulir kartu bab (hitam, nomor emas, garis)
 5: dict(lead=0.8, gap=0.3, tail=0.3),
 6: dict(lead=0.8, gap=0.3, tail=0.3),
 7: dict(lead=0.8, gap=0.3, tail=0.4),
 8: dict(lead=0.4, gap=0.3, tail=0.3),
 9: dict(lead=0.4, gap=0.3, tail=1.0),
 10: dict(lead=0.6, gap=0.25, tail=5.2, gaps={'S25': 0.6}),   # tail: tahan 3,7 s + fade 1,5 s
}
CARD = {4: ('01', 'CEGAH'), 5: ('02', 'DETEKSI'), 6: ('03', 'TELUSURI'), 7: ('04', 'BUKTIKAN')}
clean = lambda rec: ' '.join(rec.replace('**', '').replace('//', ' ').replace('/', ' ').split())
scenes, t = [], 0.0
for n in range(1, 11):
    b = BEAT[n]; ls = [l for l in lines if l[1] == n]
    start, cur, sents = t, t + fr(b['lead']), []
    for i, (sid, _, rec, tts, note) in enumerate(ls):
        if i: cur += fr(b.get('gaps', {}).get(sid, b['gap']))
        s = slot(sid)
        sents.append({'id': sid, 'text': clean(rec), 'start': round(cur, 6), 'end': round(cur + s, 6), 'rel': round(cur - start, 6),
                      'slot': round(s, 6), 'guide': guide[sid], 'source': 'take' if sid in vo else 'panduan'})
        cur += s
    t = cur + fr(b['tail'])
    sc = {'scene': n, 'start': round(start, 6), 'end': round(t, 6), 'duration': round(t - start, 6), 'sentences': sents}
    if n in CARD: sc['card'] = {'no': CARD[n][0], 'word': CARD[n][1]}
    scenes.append(sc)
(ROOT / 'timeline.json').write_text(json.dumps({'fps': FPS, 'total': round(t, 6), 'slotRule': 'panduan x 1.18 + 0.35 s', 'scenes': scenes}, indent=1, ensure_ascii=False))
for s in scenes: print(f"adegan {s['scene']:2d}  {s['start']:7.2f} - {s['end']:7.2f}  ({s['duration']:.2f} s)  " + ' '.join(f"{x['id']}={x['slot']:.2f}" for x in s['sentences']))
print(f'total {t:.2f} s = {int(t // 60)}:{t % 60:05.2f}')
assert 220 <= t <= 255, 'durasi di luar 3:40 - 4:15'
