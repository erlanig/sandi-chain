## 8. Penilaian sinematografi (contact sheet, satu bingkai per detik)

Dinilai pada `contact-sheet.png` (256 px per bingkai) dan ulang pada lebar 200 px.

- **Satu pusat cahaya:** tiap shot punya satu benda yang menerima key light (kertas, jendela log, lambang, ledger, layar UI, lempengan blok, diagram, ubin angka). Vinyet terarah menggelapkan tepi sampai sekitar 70%.
- **Diperbaiki setelah penilaian:** adegan 6a (kamera turun ke footer PDF) sempat terang merata karena halaman putih memenuhi bingkai. Key light dipersempit dan digeser ke baris footer, kecerahan kertas diturunkan 10%.
- **Siluet pada 200 px:** semua shot tetap terbaca (kertas miring dengan cap, jendela log, lambang, kartu bab, ledger di kanan, layar miring dengan kolom aturan, halaman PDF, rantai blok, diagram jaringan, tiga ubin, kartu penutup).
- **Kedalaman:** latar buram (blur 11 sampai 14 px), benda utama tajam, dan pada adegan 1, 4, 5, 6a ada tepi benda depan buram 20 px. Rack focus di adegan 1 (kertas ke daftar nama dan kembali).
- **Paling lemah:** adegan 4 berisi enam beat diagram berurutan. Ritmenya dijaga oleh close-up hash (4a) dan super "BUKAN APLIKASI. BUKAN ADMIN." (4b), tetapi tetap adegan terpadat di film.

### Disposisi temuan QA otomatis yang tersisa

Semua temuan tata letak dan ukuran teks yang tersisa ada di adegan 7 (t 3,5 sampai 8,5 s) dan **diterima sebagai disengaja**: kamera melakukan track lateral sepanjang rantai empat blok, sehingga blok di ujung rantai sedang masuk atau keluar bingkai, dan label kecil di blok terjauh mengecil karena perspektif. Tidak ada teks yang *diam* di luar margin atau di bawah ukuran minimum. Adegan lain: nol temuan.

## 9. Perubahan dari v1

| | v1 | v2 |
|---|---|---|
| Suara | Narasi Damayanti (TTS) di master, subtitel terbakar | Tanpa suara manusia di master; desain suara numpy (-26 LUFS); slot untuk rekaman tim; SRT terpisah |
| Kamera | Bidang datar 2D, dolly skala | Panggung 3D (`perspective: 1800px`): crane, push-in ≤ 8%, track lateral, tilt, orbit; potongan keras dan cut ke hitam |
| Cahaya | Rata | Key light terarah per shot, satu sapuan cahaya per shot, grading curves + colorbalance, vinyet, grain ber-seed |
| Gerak | 1 sampel per bingkai | Motion blur sungguhan: 4 sub-bingkai dalam rana 180° per bingkai |
| Format | 16:9 penuh | Letterbox 2.39:1 di cold open dan penutup |
| Bab | Judul kecil di pojok | Kartu bab hitam: nomor emas, garis, kata 220 px, sub-bass |
| Super | Subtitel narasi | Judul pendek ≤ 4 kata ("SIAPA?", "LOG BISA DIHAPUS.", "TIDAK ADA KOTAK HITAM.", "58 DARI 64 KARAKTER BERUBAH") |
| Serah terima | Film jadi | `master-sfx.mp4`, `guide-teleprompter.mp4`, naskah MD/PDF, SRT, `tools/vo.py` (mode `--pas` dan `--atur-ulang`) |
| Determinisme | Sebagian bingkai berbeda bila urutan seek berbeda | Lapisan dirasterisasi ulang tiap bingkai di mode render: semua bingkai uji identik |

Tetap dari v1: mesin `window.seek`, klien CDP lewat pipe, tangkapan UI asli (`assets/ui/`), `facts.py` (diperluas), dan QA tata letak (diperluas: letterbox, ukuran teks tampil, teleprompter).

## 10. Penyimpangan dari brief dan hal yang tidak bisa diverifikasi

- **ffmpeg 9.0.1**, bukan 7.1 seperti tertulis di brief. Semua filter yang diminta (`tmix`, `curves`, `colorbalance`, `vignette`, `noise`, `loudnorm`, `afftdn`, `deesser`, `silencedetect`) tersedia dan dipakai.
- **`gh` tidak terpasang.** Status CI PR #2 dibaca langsung dari GitHub (`/commit/<sha>/status-details`, data yang sama dengan `gh pr checks 2`). Kepala PR #2 (`e5fd737`) diverifikasi lewat API publik GitHub pada 13 November 2026; API itu tidak bisa dijangkau dari mesin ini saat render.
- **`pdftoppm` tidak terpasang.** Halaman PDF ber-watermark di adegan 6 memakai tangkapan v1 yang sudah ada (`assets/ui/leak-1.png`, keluaran `WatermarkService` kelas RAHASIA). Tidak dirender ulang.
- **Tangkapan UI tidak diambil ulang.** `frontend/node_modules` belum terpasang di checkout ini, jadi build produksi + API tiruan v1 tidak dijalankan ulang; tangkapan v1 dipakai apa adanya (sudah tema gelap, DPR 2, berlabel DATA SIMULASI di film).
- **Skor risiko 84 dan 56** berasal dari tangkapan v1 (aturan `behavior.ts` atas data tiruan); tidak dihitung ulang dalam render ini.
- **Uji 28 pengecekan ujung ke ujung (`demo.mjs`)** tidak dijalankan (butuh jaringan Fabric), jadi angka itu tidak tampil di film.
- **Ukuran master besar** (sekitar 60 Mbps, ±1,9 GB) karena grain temporal pada CRF 14 sesuai brief. Untuk dikirim lewat jaringan, buat salinan distribusi terpisah; master tidak diubah.
- **`vo.py` diuji dengan rekaman tiruan** (klip panduan diperlambat), bukan suara tim. Rantai suara manusia (de-noise, de-ess, kompresor) belum diuji pada rekaman mikrofon sungguhan.
