# SIGAP BALITA — Sistem Pakar Rekomendasi Tata Laksana Stunting

Prototipe sistem pakar berbasis aturan untuk membantu kader Posyandu, bidan,
ahli gizi, dan dokter menentukan status pertumbuhan balita 0–59 bulan,
mengenali risiko stunting, serta menyusun rekomendasi tata laksana dan
rujukan berjenjang.

Keluaran sistem adalah **rekomendasi pendukung keputusan, bukan diagnosis**.
Keputusan akhir tetap pada tenaga kesehatan (RB-01).

---

## Cara menjalankan (Windows, satu klik)

Prasyarat: **Python 3.11+**, **Node.js 20+**, dan **PostgreSQL 17** lokal
(host `localhost`, port `5432`, user `postgres`, password `admin123`, database
`sigap_balita`).

1. Klik dua kali **`start-sigap.bat`** di folder `sigap-balita`. Skrip membuka
   dua jendela:
   - **SIGAP API :8000** — backend FastAPI + seed otomatis dari Excel ke PostgreSQL
   - **SIGAP Web :3000** — frontend Next.js

   **Demo sidang (juri scan QR di HP):** pakai **`start-sigap-hp.bat`** — WiFi
   laptop dan HP harus sama. QR otomatis (`qr-demo-juri.png`). Panduan:
   `docs/AKSES_HP_JURI.md`.
2. Buka **http://localhost:3000**, masuk dengan akun demo di bawah.
3. Dokumentasi API interaktif: **http://localhost:8000/docs**.

Jika database `sigap_balita` belum ada, buat dulu di PowerShell:

```powershell
& "C:\Program Files\PostgreSQL\17\bin\psql.exe" -U postgres -c "CREATE DATABASE sigap_balita;"
```

> Jika Windows Defender/SmartScreen menahan skrip, jalankan manual di dua
> terminal (lihat bagian berikut).

### Menjalankan manual (tanpa .bat)

Terminal 1 — backend:

```powershell
cd C:\Users\Acer\sigap-balita\backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DATABASE_URL="postgresql+psycopg://postgres:admin123@localhost:5432/sigap_balita"
$env:AUTO_SEED="true"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

> Catatan PowerShell 5.1: jangan pakai `.venv\Scripts\activate` bila
> ExecutionPolicy memblokir `Activate.ps1`; panggil `.venv\Scripts\python.exe`
> langsung seperti di atas (tidak perlu mengubah policy).

Terminal 2 — frontend:

```powershell
cd C:\Users\Acer\sigap-balita\frontend
npm install
npm run dev
```

Kemudian buka http://localhost:3000.

Data demo (28 balita, 221 kunjungan, 26 penilaian) akan ter-seed otomatis pada
startup pertama karena `AUTO_SEED=true`. Untuk mengulang dari nol, kosongkan
tabel (atau drop/recreate database `sigap_balita`) lalu jalankan lagi.

### Mode uji otomatis (tanpa menyentuh database demo)

`pytest` memakai database uji sendiri (SQLite sementara di folder temp), jadi
aman dijalankan kapan saja:

```powershell
cd C:\Users\Acer\sigap-balita\backend
.venv\Scripts\python.exe -m pytest -q
```

### Menjalankan dengan Docker

```powershell
cd sigap-balita
docker compose up --build
```

- Web: http://localhost:3000
- API: http://localhost:8000/docs
- PostgreSQL 16 di dalam jaringan Compose (port 5432 terbuka ke host untuk
  inspeksi).

---

## Akun demo

| Pengguna | Kata sandi | Peran            | Yang bisa dilakukan                                        |
|----------|------------|------------------|------------------------------------------------------------|
| `kader`  | `kader123` | Kader Posyandu   | Input pengukuran, lihat hasil & grafik balita di fasilitasnya |
| `bidan`  | `bidan123` | Bidan Desa       | Semua di atas + dashboard + koreksi hasil (wajib alasan)   |
| `gizi`   | `gizi123`  | Ahli Gizi        | Sama dengan bidan                                          |
| `dokter` | `dokter123`| Dokter Puskesmas | Sama dengan bidan                                          |
| `pakar`  | `pakar123` | Dosen Pakar      | Lihat/ubah/setujui basis aturan, baca audit log            |
| `admin`  | `admin123` | Administrator    | Dashboard, audit, manajemen                                   |

Semua kata sandi di-hash dengan bcrypt. Untuk produksi, ganti `SECRET_KEY` dan
kata sandi bawaan.

---

## Alur demo 5 menit (untuk presentasi Kamis)

1. **Masuk** sebagai `kader` (tombol demo di halaman masuk mengisi otomatis).
2. **Ukur & Nilai** → pilih anak (mis. `BLT-2026-0002` Beruasi Akira) → isi
   BB 10,5 kg, PB 84 cm, LiLA 14,5 → centang satu faktor risiko → **Hitung**.
3. Tunjukkan kartu hasil: tiga status (BB/U, PB/U, BB/PB), z-score, level
   rujukan, ringkasan untuk orang tua.
4. Klik **"Buka jejak penalaran"** → tunjukkan aturan yang terpicu (R-01, R-06,
   R-09, dst.) beserta alasan `karena: z_wfa=-3.20, ...`, resolusi konflik
   RB-03, dan fakta yang dipakai.
5. Buka **Grafik pertumbuhan**: garis BB/U anak, pita median/−3 SD/+2 SD WHO,
   dan segmen merah bila BB tidak naik.
6. Ganti akun ke `bidan` → **Dashboard** (distribusi status, level rujukan,
   faktor risiko) → coba **Koreksi hasil** dengan alasan.
7. Ganti akun ke `pakar` → **Basis Aturan**: ubah CF R-09 → versi naik ke 2,
   status kembali `draft` → klik **Setujui** → aktif lagi. **Audit** mencatat
   semuanya.
8. Ganti akun ke `dokter`/`admin` → **Audit** untuk menunjukkan jejak lengkap.

---

## Struktur repositori

```
sigap-balita/
├── docker-compose.yml
├── start-sigap.bat
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── seed/Rekap_Posyandu_Kalimas_2026.xlsx
│   ├── app/
│   │   ├── main.py              # FastAPI, middleware, rate limit, CORS
│   │   ├── config.py            # environment
│   │   ├── db.py                # SQLAlchemy engine/session
│   │   ├── models.py            # 13 tabel (Tabel 7 proposal)
│   │   ├── schemas.py           # Pydantic request/response
│   │   ├── security.py          # JWT, bcrypt, RBAC matrix
│   │   ├── seed.py              # impor Excel + aturan + pengguna
│   │   ├── routers/             # auth, children, assessments, rules, dashboard
│   │   └── services/
│   │       ├── assessment.py    # orkestrasi: ukur → z-score → inferensi → simpan
│   │       ├── zscore/          # LMS WHO, klasifikasi Permenkes 2/2020
│   │       └── inference/       # forward chaining, CF, resolusi konflik
│   └── tests/                   # 100 tes (unit + integrasi API)
└── frontend/
    ├── Dockerfile
    ├── app/(app)/               # beranda, ukur, balita, dashboard, aturan, audit
    ├── app/masuk/               # login
    ├── components/              # Shell, ResultView, GrowthChart, SessionProvider
    └── lib/                     # api client, format/label
```

---

## Pemetaan ke proposal (FR / NFR)

| Kebutuhan proposal | Implementasi |
|--------------------|--------------|
| FR-01 Pencatatan data balita | `POST /api/v1/children`, `POST /api/v1/assessments`, validasi rentang & konsistensi umur/ukuran |
| FR-02 Perhitungan z-score LMS WHO | `app/services/zscore/calculator.py`, tabel LMS resmi WHO 2006 (BB/U, PB/U, BB/PB, BB/TB, LiLA/U), koreksi |z|>3 |
| FR-03 Klasifikasi status gizi | `classify_wfa / classify_lhfa / classify_wfl` sesuai Permenkes No. 2 Tahun 2020 |
| FR-04 Deteksi risiko stunting | R-05 (growth faltering / PB/U < −2), R-06 (faktor risiko ≥ 2) |
| FR-05 Deteksi tanda bahaya | R-03 (BB/TB < −3, edema, LiLA < 11,5 cm usia 6–59 bln), R-04 (komplikasi), tampil paling atas & berwarna kontras |
| FR-06 Rekomendasi tata laksana | Tiap rekomendasi menyimpan `rule_id` + `guideline_ref` + `follow_up_date` |
| FR-07 Level rujukan 0–3 | `level 0..3`, `referral_label`, urgency `rutin/terjadwal/segera` |
| FR-08 Pemantauan longitudinal | `GET /api/v1/children/{id}/growth` + grafik SVG pita WHO + deteksi faltering |
| FR-09 Fasilitas penjelasan | `GET /api/v1/assessments/{id}/explain`, tombol "Mengapa?" menampilkan aturan, alasan, fakta, CF |
| FR-10 Penanganan data tidak lengkap | `check_completeness`, `assess_plausibility`, R-10, `certainty_cf` turun, `data_gaps` |
| FR-11 Edukasi orang tua | `explanation.summary` berbahasa sederhana tanpa label sinis |
| FR-12 Manajemen pengetahuan pakar | `/api/v1/rules` GET/POST/PUT + `/approve`, versi naik, status draft→aktif, validasi struktur |
| FR-13 Dashboard agregat | `GET /api/v1/dashboard`, halaman Dashboard |
| FR-14 Audit log | tabel `audit_logs`, `GET /api/v1/audit`, semua aksi tercatat dengan aktor, peran, waktu |
| NFR-01 Kinerja < 2 dtk | Inferensi < 20 ms; z-score O(log n) pada tabel |
| NFR-02 Ketersediaan | Docker healthcheck; PostgreSQL lokal + seed otomatis; mode SQLite hanya untuk uji otomatis |
| NFR-03 Akurasi vs WHO | Validasi kasus resmi WHO anthro (0,24; −3,29); 50 tes z-score; metadata versi + checksum tabel |
| NFR-05 Keamanan | JWT HS256, bcrypt, RBAC, rate limit 120/menit, header keamanan, error tidak membocorkan detail |
| NFR-06 Privasi | Pseudonim `BLT-2026-xxxx`, NIK tidak disimpan, soft delete, retensi, minimisasi fakta |
| NFR-07 Usability | Alur 1 halaman input → hasil, label Bahasa Indonesia |
| NFR-08 Keterjelasan | Semua rekomendasi membawa aturan & rujukan pedoman |
| NFR-09 Maintainability | Aturan berbasis JSON, modul zscore/inference murni dan teruji |
| NFR-10 Observability | `/health`, audit log, `rules_version` tersimpan per inferensi |

### Aturan bawaan (Tabel 9 diperluas)

| ID | Kondisi ringkas | Kesimpulan | Level | CF |
|----|-----------------|------------|-------|-----|
| R-01 | z BB/U < −3 | BB sangat kurang | 2 | 0,95 |
| R-02 | −3 ≤ z BB/U < −2 | BB kurang | 2 | 0,90 |
| R-03 | z BB/TB < −3, edema, atau LiLA < 11,5 (6–59 bln) | Gizi buruk — tanda bahaya | 3 (segera) | 0,97 |
| R-04 | Tanda bahaya + komplikasi (muntah, letargi, kejang, dll.) | Gizi buruk dengan komplikasi | 3 (darurat) | 0,98 |
| R-05 | Faltering atau z PB/U < −2 | Berisiko stunting | 1 | 0,85 |
| R-06 | Faktor risiko aktif ≥ 2 | Berisiko stunting (faktor berganda) | 1 | 0,75 |
| R-07 | Kontak TBC / batuk lama + BB turun | Curiga infeksi kronis | 2 | 0,80 |
| R-08 | Infeksi berulang + (stunting/underweight) | Infeksi memperberat risiko | 2 | 0,78 |
| R-09 | BB/U dan PB/U normal, risiko < 2 | Pertumbuhan normal | 0 | 0,92 |
| R-10 | Data kritis hilang atau tidak wajar | Perlu ukur ulang | 1 | 0,60 |

Prioritas resolusi konflik (RB-03): **tanda bahaya > klasifikasi > risiko**;
CF digabung dengan rumus Shortliffe–Buchanan `CF = CF1 + CF2 × (1 − CF1)`.

---

## Hasil pengujian

```
cd backend
pytest -q
```

- **100 tes lulus** (0 gagal): 50 tes z-score, 28 tes inferensi, 22 tes API.
- Kasus acuan resmi WHO anthro: BB 17 kg / 1522 hari / perempuan → z = 0,24 ✓;
  PB 50 cm / 44 hari / laki-laki → z = −3,29 ✓.
- Uji batas klasifikasi pada −3, −2, −1, +1, +2, +3 SD.
- Uji integrasi: login, RBAC (kader 403 di dashboard/rules/audit), alur
  penilaian, explain, override, growth, update aturan, audit, health.

---

## Data dan keterbatasannya (penting untuk laporan)

Lihat `docs/CATATAN_DATA.md`. Ringkasnya:

- Excel memuat **29 baris**; 1 baris tanpa tanggal lahir dilewati, 2 balita
  tidak punya kunjungan dalam rentang 0–59 bulan → **28 balita, 221 kunjungan**.
- **Jenis kelamin tidak ada di Excel** → diisi sebagai `asumsi` (terlihat di
  UI sebagai lencana "data asumsi"), karena z-score WHO wajib dipisah L/P.
- **Faktor risiko (BBLR, prematur, imunisasi, sanitasi, ASI/MP-ASI)** tidak ada
  → diisi `dummy` untuk 16 balita dan ditandai `source: dummy`.
- **LiLA hampir kosong** (2 entri), Vit-A 5 centang. LiLA bersifat opsional
  (hanya menurunkan keyakinan), tidak menghentikan klasifikasi.
- Jadi angka prevalensi di dashboard adalah **ilustrasi demo**, bukan klaim
  epidemiologis Posyandu Kalimas.

---

## Batasan prototipe (jujur untuk sidang)

- Belum ada implementasi e-PPGBM / SATUSEHAT (proposal menaruhnya tahap
  berikutnya).
- `Base.metadata.create_all` dipakai untuk prototipe; produksi perlu Alembic.
- CF adalah nilai pakar awal yang belum dikalibrasi dengan gold standard
  (NF R-04 meminta validasi pakar — langkah berikutnya).
- Frontend menyimpan token di `sessionStorage` (hilang saat tab ditutup).
- Rate limit disimpan di memori proses (cukup untuk 1 instance).
