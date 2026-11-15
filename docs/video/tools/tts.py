"""Trek panduan (BUKAN hasil akhir): say -v Damayanti -r 150 per kalimat, ukur durasinya.
Pakai: python3 -I tools/tts.py  -> out/audio/guide/Sxx.wav, out/audio/durations.json"""
import json, subprocess, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
RATE = '150'
out = ROOT / 'out/audio/guide'
out.mkdir(parents=True, exist_ok=True)
dur = {}
for sid, scene, rec, tts, note in json.loads((ROOT / 'tools/narration.json').read_text()):
    aiff, wav = out / f'{sid}.aiff', out / f'{sid}.wav'
    subprocess.run(['say', '-v', 'Damayanti', '-r', RATE, '-o', str(aiff), tts], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(aiff), '-ar', '48000', '-ac', '1',
                    '-af', 'silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse',
                    str(wav)], check=True)
    d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(wav)],
                             capture_output=True, text=True, check=True).stdout)
    dur[sid] = round(d, 3); aiff.unlink()
(ROOT / 'out/audio/durations.json').write_text(json.dumps({'rate': int(RATE), 'voice': 'Damayanti', 'durations': dur}, indent=1))
print(f'rate {RATE}: {len(dur)} klip, total {sum(dur.values()):.1f} s; slot total {sum(d * 1.18 + 0.35 for d in dur.values()):.1f} s')
