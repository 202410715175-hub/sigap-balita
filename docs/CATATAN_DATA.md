# Catatan Data — Rekap Posyandu Kalimas 2026

Dokumen ini menjelaskan isi `Rekap_Posyandu_Kalimas_2026.xlsx`, apa yang
**ada** dan **tidak ada**, serta bagaimana sistem menanganinya. Penting untuk
ditulis di laporan agar tidak mengklaim lebih dari yang datanya dukung.

## Isi asli Excel

| Sheet | Isi |
|-------|-----|
| `Identitas` | 29 baris: No, Nama, Tanggal Lahir, Halaman Kartu |
| `Rekap Gabungan` | 29 baris × 12 bulan × 5 kolom (BB, TB, LK, Lila, Vit-A) |
| `Rekap BB/TB/LK/Lila/Vit-A` | Salinan per indikator + kolom "Jumlah Data" |
| `Catatan` | Keterangan sumber: "berdasarkan 29 halaman kartu", NIK tidak dimasukkan |

**Kosakata kolom asli**: `BB (kg)`, `TB (cm)`, `LK (cm)`, `Lila (cm)`,
`Vit-A` (tanda ✓). Tidak ada kolom lain.

## Rekonsiliasi saat impor (seed)

| Kejadian | Jumlah | Perlakuan |
|----------|--------|-----------|
| Baris tanpa tanggal lahir ("Nama pada kartu kurang terbaca") | 1 | Dilewati, dicatat di log seed |
| Tanpa data pengukuran (Ezrailan Afzal Wijaya, El Barca Kairan Pratama) | 2 | Balita terdaftar, 0 kunjungan |
| Usia > 59 bulan pada kunjungan terakhir (Meidya Mega Humamira Sibarani — lahir 2021, umur 66–67 bln di akhir 2026; 2 balita tanpa kunjungan dalam rentang) | 2 | Tidak dibuatkan inferensi; kunjungan tetap tersimpan |
| Kolom bulan yang jatuh sebelum tanggal lahir (Azkia Meysha Kamari lahir 20-05-2026, ada nilai Apr/Mei) | 0 terdeteksi | Filter `visit_date < birth_date` aktif; bila ada, dilewati |
| **Hasil akhir** | **28 balita, 221 kunjungan, 26 inferensi** | |

## Yang TIDAK ada di Excel dan bagaimana diisi

| Data | Status asli | Perlakuan di prototipe | Tanda di sistem |
|------|-------------|------------------------|-----------------|
| **Jenis kelamin** | Tidak ada | Diisi tebakan dari nama (14 P, 14 L) — z-score WHO tidak bisa dihitung tanpa ini | `Child.data_source = "asumsi"`; lencana "data asumsi" di UI |
| BBLR / berat lahir | Tidak ada | 1 anak (Zihan) diberi 2,3 kg untuk mendemokan R-06 | `RiskFactor.source = "dummy"` |
| Prematur | Tidak ada | — | — |
| ASI eksklusif, MP-ASI | Tidak ada | Dummy untuk beberapa anak | `dummy` |
| Imunisasi | Tidak ada | Dummy | `dummy` |
| Sanitasi / air bersih | Tidak ada | Dummy | `dummy` |
| Infeksi berulang, kontak TBC, wilayah endemis | Tidak ada | Dummy | `dummy` |
| **LiLA** | Hanya 2 entri (Aira Jun-2026; Azkia Jun & Jul-2026) | Dipakai apa adanya; dianggap opsional (hanya menurunkan keyakinan) | — |
| **Vitamin A** | 5 centang (Agustus: 4 anak; Februari: 1 anak) | Disimpan di `Measurement.vit_a` | — |
| Lingkar kepala | Sebagian terisi (kolom LK) | Disimpan, tidak dipakai aturan | — |
| Status edema, komplikasi (muntah/letargi/kejang) | Tidak ada | Hanya tersedia lewat formulir manual; default `False` | — |

Konsekuensi: **dashboard prevalensi (stunting 3, pendek, gizi kurang 1, obesitas
2, dll.) adalah ilustrasi**, bukan angka resmi Posyandu. Kalau laporan memuat
angka ini, tulis "hasil prototipe pada data contoh", bukan "prevalensi
Kalimas".

## Yang perlu dikoreksi petugas sebelum data dipakai nyata

1. Isi **jenis kelamin** semua anak dari kartu asli (field ada di formulir
   "Daftarkan balita", tetapi belum ada endpoint PATCH; sementara bisa lewat
   seed `SEX_ASSUMPTION` di `backend/app/seed.py`).
2. Ganti `RISK_DUMMY` dengan hasil wawancara kader (faktor risiko nyata).
3. Lengkapi LiLA untuk usia 6–59 bulan bila alat tersedia.
4. Konfirmasi nama yang ditandai "(bacaan perlu cek)" dan "kurang terbaca".
5. Cocokkan kembali angka tulisan tangan yang meragukan (lihat sheet `Catatan`).

## Catatan teknis pemetaan bulan

Setiap kolom bulan dipetakan ke tanggal **15** bulan tersebut (tanggal
penimbangan Posyandu). Umur dihitung dalam hari penuh dari tanggal lahir;
z-score memakai tabel LMS harian sehingga tanggal 15 tidak menimbulkan
kesalahan berarti (deviasi maksimal ~15 hari ≈ 0,01–0,03 SD).
