"""Rasio kontras teks SETELAH grading (WCAG). Warna dilewatkan ke filter grading yang sama dengan film (tanpa grain/vinyet),
lalu rasio dihitung dari warna hasil. Pakai: python3 -I tools/contrast.py  -> out/qa/contrast.json"""
import json, pathlib, subprocess, re
import site, sys
if site.getusersitepackages() not in sys.path: sys.path.append(site.getusersitepackages())   # agar jalan juga dengan python3 -I
from PIL import Image
ROOT = pathlib.Path(__file__).resolve().parent.parent
GRADE = re.search(r'export const GRADE = "(.+)";', (ROOT / 'render.mjs').read_text()).group(1)
def hx(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def blend(fg, a, bg): return tuple(round(f * a + b * (1 - a)) for f, b in zip(fg, bg))
def lum(c):
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (f(x / 255) for x in c); return 0.2126 * r + 0.7152 * g + 0.0722 * b
def ratio(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True); return (la + 0.05) / (lb + 0.05)
INK = hx('#ecebe0'); BG = hx('#0d170f'); DARK = hx('#070c08'); LAYER = hx('#161b14'); LAYER2 = hx('#1d2419'); PAPER = hx('#f3f4f0'); BLACK = (0, 0, 0)
# (nama, teks, latar, teks besar >= 48 px tebal?)
pairs = [
 ('teks terang / latar', INK, BG, False), ('teks terang / latar tergelap', INK, DARK, False), ('teks terang / panel', INK, LAYER, False),
 ('teks redup 60% / latar', blend(INK, .6, BG), BG, False), ('teks redup 60% / panel', blend(INK, .6, LAYER), LAYER, False),
 ('teks redup 60% / baris ledger', blend(INK, .6, LAYER2), LAYER2, False), ('khaki / latar', hx('#a9b665'), BG, False), ('khaki / panel', hx('#a9b665'), LAYER, False),
 ('khaki / baris ledger', hx('#a9b665'), LAYER2, False), ('emas terang / latar', hx('#f1cf6a'), BG, False), ('emas terang / pelat label', hx('#f1cf6a'), blend(hx('#080d09'), .9, BG), False),
 ('emas (nomor bab 64 px) / hitam', hx('#d4a72c'), BLACK, True), ('merah terang #e8605a / panel', hx('#e8605a'), LAYER, False), ('merah terang #e8605a / baris ledger', hx('#e8605a'), LAYER2, False),
 ('merah cap #d9382f / kertas (cap 92 px)', hx('#d9382f'), PAPER, True), ('tinta / kertas', hx('#1b2016'), PAPER, False), ('putih / pil merah (56 px)', (255, 255, 255), hx('#d9382f'), True),
 ('hitam-hijau / pil khaki', hx('#141a10'), hx('#a9b665'), False), ('teks letterbox 72% / hitam', blend(INK, .72, BLACK), BLACK, False),
 ('aturan non-aktif 60% / latar', blend(INK, .6, DARK), DARK, False), ('teks penutup 75% / latar', blend(INK, .75, hx('#040705')), hx('#040705'), False),
 ('teleprompter redup 56% / hitam (bukan master)', blend(INK, .56, BLACK), BLACK, False),
]
cols = [c for p in pairs for c in (p[1], p[2])]
sw = Image.new('RGB', (len(cols) * 16, 16))
for i, c in enumerate(cols): sw.paste(c, (i * 16, 0, i * 16 + 16, 16))
q = ROOT / 'out/qa'; q.mkdir(parents=True, exist_ok=True)
sw.save(q / 'swatch.png')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(q / 'swatch.png'), '-vf', GRADE, str(q / 'swatch-graded.png')], check=True)
g = Image.open(q / 'swatch-graded.png').convert('RGB')
out, bad = [], 0
for i, (name, fg, bg, big) in enumerate(pairs):
    a, b = g.getpixel((i * 32 + 8, 8)), g.getpixel((i * 32 + 24, 8))
    r0, r1 = ratio(fg, bg), ratio(a, b); need = 3.0 if big else 4.5; ok = r1 >= need
    bad += not ok
    out.append({'pair': name, 'before': round(r0, 2), 'after': round(r1, 2), 'min': need, 'ok': bool(ok), 'largeText': big})
    print(f"{r1:5.2f} (sebelum {r0:5.2f})  {'OK ' if ok else 'LOW'}  min {need}  {name}")
json.dump({'grade': GRADE, 'pairs': out}, open(q / 'contrast.json', 'w'), indent=1, ensure_ascii=False)
print('di bawah ambang:', bad)
