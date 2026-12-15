# Panduan 3 Hari — Senin 14 s.d. Kamis 17 Desember 2026

Deadline: **Kamis 17 Desember 2026**. Prototipe kode sudah ada di repo ini;
panduan ini adalah urutan kerja yang realistis dari sekarang sampai siap demo.

## Status hari ini (Senin malam, sudah selesai)

- [x] Mesin z-score WHO (5 tabel LMS) + 50 tes, kasus acuan WHO cocok.
- [x] Mesin inferensi forward chaining + CF + resolusi konflik + 10 aturan.
- [x] Backend FastAPI: auth JWT, RBAC 6 peran, 20+ endpoint, audit log.
- [x] Frontend Next.js: login, Ukur & Nilai, hasil + "Mengapa?", grafik,
      data balita, dashboard, basis aturan, audit.
- [x] Seed dari Excel: 28 balita, 221 kunjungan, 26 penilaian.
- [x] Docker Compose (PostgreSQL) + `start-sigap.bat`.
- [x] 100 tes lulus (`pytest -q`).

## Selasa 15 Desember — "jalan di laptop sendiri"

**Pagi (2–3 jam) — coba jalankan di laptopmu**
1. Install Python 3.11+ dan Node 20+ bila belum.
2. Klik dua kali `sigap-balita\start-sigap.bat`; tunggu jendela API dan Web.
3. Buka http://localhost:3000, masuk `kader / kader123`.
4. Uji 4 hal ini, kalau ada yang error catat pesannya:
   - login → beranda; `Ukur & Nilai` → hitung → lihat hasil → "Buka jejak penalaran";
   - `Data Balita` → klik "Riwayat" → grafik muncul;
   - login `bidan` → Dashboard → koreksi hasil;
   - login `pakar` → ubah aturan → setujui → cek Audit.
5. (Opsional) coba `docker compose up --build` bila Docker Desktop ada.
6. Jalankan `pytest -q` di backend, simpan tangkapan layarnya.

**Sore (2–3 jam) — perbaiki data agar tidak mudah dipatahkan penguji**
1. Buka kartu asli; isi **jenis kelamin** semua balita (paling penting:
   z-score WHO salah bila sex salah). Ganti `SEX_ASSUMPTION` di
   `backend/app/seed.py`, lalu hapus `sigap_balita.db` dan jalankan ulang.
2. Ganti `RISK_DUMMY` dengan faktor risiko yang benar-benar ada di kartu.
   Bila tidak ada data, biarkan kosong — sistem tetap jalan dan menandai
   "data belum lengkap".
3. Pastikan 2 balita tanpa kunjungan dan 1 baris tanpa tanggal lahir sudah
   dijelaskan di laporan.

**Malam — tangkapan layar untuk laporan**
Ambil 8 screenshot: login, Ukur & Nilai terisi, kartu hasil, jejak penalaran,
grafik pertumbuhan, dashboard, basis aturan, audit log. Simpan di folder
`docs/gambar/`.

## Rabu 16 Desember — laporan + slide

**Pagi (3–4 jam) — laporan (10–15 halaman)**
Susun urutan bab berikut; setiap bab bisa disalin dari kode/dokumen:
1. Pendahuluan: ringkas 5W+1H dari proposal.
2. Metode: z-score LMS WHO, klasifikasi Permenkes 2/2020, forward chaining,
   CF Shortliffe–Buchanan, resolusi konflik RB-03.
3. Implementasi: struktur folder, tabel DB, endpoint (tabel FR→endpoint).
4. Hasil uji: tabel 100 tes lulus, 2 kasus acuan WHO, tabel batas SD,
   tangkapan layar.
5. **Keterbatasan data**: salin isi `docs/CATATAN_DATA.md` (wajib jujur di sini).
6. Kesimpulan dan saran (validasi pakar, e-PPGBM/SATUSEHAT).

**Sore (2 jam) — slide 10–12 halaman**
1. Judul + anggota + dosen pengampu.
2. Masalah (stunting, keterlambatan deteksi, variasi rujukan).
3. Tujuan & ruang lingkup.
4. Arsitektur (lapisan UI → API → zscore → inference → KB → auditor).
5. Alur data (activity diagram ringkas).
6. Basis aturan: 10 aturan, contoh R-03 dan R-09.
7. Demo (5 menit, ikuti `README.md` bagian "Alur demo 5 menit").
8. Hasil uji: 100 tes, validasi WHO.
9. Keterbatasan & langkah lanjut.

**Malam — latihan sekali**
Jalankan demo penuh di laptopmu dua kali tanpa melihat catatan; pastikan
`start-sigap.bat` selesai sebelum presentasi (data seed tersimpan di
`sigap_balita.db`, jadi startup kedua lebih cepat).

## Kamis 17 Desember — deadline

1. **Pagi**: cadangan `sigap-balita` (kecuali `node_modules` dan `.venv`)
   ke flashdisk/Google Drive; zip seluruh repo untuk dikumpulkan.
2. Jalankan `start-sigap.bat` 15 menit sebelum jadwal; biarkan jendela
   terbuka. Semuanya lokal (PostgreSQL lokalhost + Next.js) sehingga aman tanpa internet.
3. Siapkan jawaban 3 pertanyaan yang hampir pasti muncul:
   - *Kenapa z-score saya bisa beda dengan kalkulator WHO?* → lihat tabel
     batas; selisih ≤ 0,01 SD; koreksi ekstrem hanya untuk indikator berbasis
     berat. Tunjukkan `tests/test_zscore.py` kasus 0,24 dan −3,29.
   - *Kenapa ada data dummy?* → Excel tidak memuat jenis kelamin & faktor
     risiko; semua ditandai `asumsi`/`dummy` di database dan di UI.
   - *Bagaimana kalau data tidak lengkap / salah?* → R-10, sistem minta ukur
     ulang dan menurunkan CF, tidak mengklasifikasi paksa (RB-04).
4. Kirim laporan + repo. Selesai.

## Kalau waktu mepet (prioritas)

1. Demo jalan di laptop sendiri. (wajib)
2. Screenshot untuk laporan. (wajib)
3. Laporan bab hasil + keterbatasan. (wajib minimal 6 halaman)
4. Slide. (penting)
5. Koreksi jenis kelamin dari kartu asli. (bagus bila ada waktu)
6. Docker Compose. (opsional; PostgreSQL lokal sudah cukup untuk demo)
