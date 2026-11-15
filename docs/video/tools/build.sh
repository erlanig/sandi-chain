#!/usr/bin/env bash
# Bangun keluaran pertama (sebelum rekaman): master-sfx.mp4, guide-teleprompter.mp4, naskah, SRT, contact sheet, QA.
# Prasyarat: `python3 -m http.server 8765 --bind 127.0.0.1` berjalan dari docs/video.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -I tools/tts.py                 # trek panduan + durasi
python3 -I tools/timeline.py            # slot -> timeline.json
python3 -I tools/facts.py               # ukur ulang fakta
node render.mjs --no-final "$@"         # adegan (hanya yang berubah)
node tools/cues.mjs
python3 -I tools/sfx.py                 # desain suara -> out/audio/sfx-mix.wav
node render.mjs                         # sambung + grading + vinyet + grain -> out/master-sfx.mp4
python3 -I tools/guide_track.py
node tools/teleprompter.mjs             # out/guide-teleprompter.mp4
python3 -I tools/naskah.py && node tools/pdf.mjs out/naskah-rekaman.html out/naskah-rekaman.pdf
python3 -I tools/srt.py
ffmpeg -v error -y -i out/master-sfx.mp4 -vf "fps=1,scale=256:144,tile=15x17:padding=2:color=0x222222" -frames:v 1 out/contact-sheet.png
node tools/qa.mjs
python3 -I tools/contrast.py
python3 -I tools/report.py
