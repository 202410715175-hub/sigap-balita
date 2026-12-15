# Deploy SIGAP BALITA di Railway (backend + database) + Vercel (web)

Panduan ini dari **nol sampai juri bisa login** dari HP. Railway menggantikan
Render: API FastAPI dijalankan sebagai **Docker** (`backend/Dockerfile`), database
**PostgreSQL** ada di project Railway yang sama, frontend tetap **Vercel**.

> Singkatnya: yang gagal login sebelumnya bukan Vercel-nya, tetapi **API belum
> bisa dihubungi**. Setelah langkah ini, urutannya: Railway hidup → `API_URL`
> di Vercel → `CORS_ORIGINS` di Railway.

---

## Bagian 0 — Persiapan (di laptop, sekali)

### 0.1 Push kode terbaru ke GitHub

Perubahan penting untuk deploy (port `PORT` + normalisasi URL database) harus
ikut terkirim:

```powershell
cd C:\Users\Acer\sigap-balita
git add backend\Dockerfile backend\app\config.py backend\railway.toml railway.toml
git commit -m "Railway: dukung PORT dan URL database cloud"
git push
```

### 0.2 Pastikan file seed ikut di repo

Tanpa file Excel, login tetap bisa (`kader`/`kader123`) tetapi dashboard kosong.

```powershell
git add -f backend\seed\Rekap_Posyandu_Kalimas_2026.xlsx
git commit -m "Sertakan seed Posyandu untuk demo cloud"
git push
```

Cek di GitHub: `backend/seed/Rekap_Posyandu_Kalimas_2026.xlsx` terlihat.

### 0.3 Catatan biaya Railway (penting)

Railway punya **Free plan** (aktif sejak Des 2026): $5 kredit per bulan, tanpa
kartu kredit, tetapi **service tidur saat idle** dan bangun saat ada permintaan.
Akun baru juga dapat **trial 30 hari**. Untuk sidang, buka dulu URL API beberapa
detik sebelum demo agar “bangun”. Kalau butuh selalu hidup, **Hobby $5/bulan**.

---

## Bagian 1 — Railway: PostgreSQL

1. Buka https://railway.com → **Login with GitHub**.
2. **New Project** → **Provision PostgreSQL** (atau “Deploy a database” → PostgreSQL).
3. Tunggu status database **Active**.
4. Klik service **Postgres** → tab **Variables** / **Connect**:
   - Salin **`DATABASE_URL`** (bentuknya `postgresql://postgres:...@...railway.app:.../railway`).
   - Anda **tidak perlu** mengubahnya manual menjadi `postgresql+psycopg://` —
     kode SIGAP menormalkannya otomatis.

Simpan project Railway ini; API akan ditambahkan ke project yang sama.

---

## Bagian 2 — Railway: Web Service (FastAPI via Docker)

1. Di project yang sama: **+ Create** → **GitHub Repo** → pilih repo **sigap-balita**.
   (Jika repo private, izinkan Railway mengakses repo tersebut saat diminta.)
2. Buka service baru itu → **Settings**:
   - **Source** → **Root Directory**: `backend`
     (Railway akan menemukan `backend/Dockerfile` dan `backend/railway.toml`.)
   - **Build** → Builder: **Dockerfile**
   - **Deploy** → Healthcheck Path: `/api/v1/health`

   > Jangan mengarahkan Dockerfile dari root repo. `backend/Dockerfile`
   > memakai `COPY requirements.txt ./`, jadi build context **harus** folder
   > `backend`. Itulah sebabnya Root Directory wajib `backend`.
3. Tab **Variables** → **New Variable** (satu per satu):

   | Key | Nilai |
   |-----|--------|
   | `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` (reference ke service Postgres) — atau paste nilai dari Bagian 1 |
   | `SECRET_KEY` | string acak 32+ karakter (jangan pakai contoh) |
   | `AUTO_SEED` | `true` |
   | `CORS_ORIGINS` | `http://localhost:3000` (sementara; diperbarui di Bagian 4) |
   | `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` |

   Catatan: nama service Postgres bisa bukan `Postgres`. Bila reference gagal,
   paste saja URL-nya langsung (diawali `postgresql://`).

4. Tab **Settings → Networking** → **Generate Domain**.
   Salin domain, mis. `https://sigap-balita-api-production-abcd.up.railway.app`.

5. Tunggu **Deployments** berstatus **Success**. Bila gagal, buka **Deploy Logs**:
   - `ModuleNotFoundError` → pastikan Root Directory `backend`.
   - `psycopg`/connection error → cek `DATABASE_URL`.
   - Tidak listening → pastikan Dockerfile memakai `PORT` (sudah diperbaiki).

### Uji backend (jangan lanjut sebelum ini lulus)

Buka di browser:

```text
https://DOMAIN-RAILWAY-ANDA/api/v1/health
```

Harus muncul JSON dengan `"status": "ok"` dan `"database": "ok"`.

Uji login API di PowerShell:

```powershell
$body = '{"username":"kader","password":"kader123"}'
Invoke-RestMethod -Method Post -Uri "https://DOMAIN-RAILWAY-ANDA/api/v1/auth/login" -ContentType "application/json" -Body $body
```

Harus keluar `access_token` dan `user`.

---

## Bagian 3 — Vercel: hubungkan frontend ke Railway

1. https://vercel.com → project SIGAP Anda → **Settings** → **Environment Variables**.
2. Tambah/ubah:

   | Key | Nilai | Environment |
   |-----|--------|-------------|
   | `API_URL` | `https://DOMAIN-RAILWAY-ANDA` (**tanpa** `/api/v1`, tanpa garis miring di akhir) | Production, Preview |

3. **Deployments** → **⋯** pada deployment terakhir → **Redeploy**.
   (Perubahan environment **tidak** berlaku tanpa redeploy.)
4. Buka URL Vercel → login `kader` / `kader123`.

Kalau masih gagal, buka DevTools browser → **Network** → cari request
`/api/v1/auth/login`:
- **502/504** → Railway tidur/mati atau domain salah.
- **CORS error** → lanjut Bagian 4.
- **404** → `API_URL` salah (mis. masih ada `/api/v1` di belakang).

---

## Bagian 4 — CORS di Railway

1. Railway → service API → **Variables** → edit `CORS_ORIGINS`:

   ```text
   https://nama-proyek-anda.vercel.app,https://USERNAME.github.io
   ```

   Ganti dengan URL Vercel Anda dan URL GitHub Pages. Pisahkan dengan koma,
   **tanpa spasi** di awal/akhir.
2. Simpan → Railway redeploy otomatis. Tunggu **Success**.
3. Login lagi di Vercel.

---

## Bagian 5 — GitHub Pages + QR sidang

1. GitHub → repo → **Settings** → **Pages**:
   - Source: **Deploy from a branch**
   - Branch: **main**, folder: **/docs**
2. Edit `docs/index.html`:
   - `DEMO_URL` → URL Vercel Anda
   - ganti `GANTI-USERNAME` dengan username GitHub
3. Commit & push:

   ```powershell
   git add docs/index.html
   git commit -m "Pages: arahkan QR ke demo Vercel"
   git push
   ```

4. Buka `https://USERNAME.github.io/sigap-balita/` → harus redirect ke Vercel.
5. Buat QR:

   ```powershell
   python -m pip install segno
   python tools\buat_qr.py "https://USERNAME.github.io/sigap-balita/" qr-sidang-github
   ```

---

## Bagian 6 — Ceklist sidang

- [ ] `https://DOMAIN-RAILWAY/api/v1/health` → `ok`, `database: ok`
- [ ] Login berhasil di URL **Vercel**
- [ ] Dashboard menampilkan data (seed Excel + `AUTO_SEED=true`)
- [ ] QR github.io mengarah ke Vercel dan bisa dibuka di HP
- [ ] 2–3 menit sebelum sidang: buka halaman Vercel sekali (bangunkan Railway
      Free yang idle)
- [ ] Cadangan lokal bila internet jelek: `start-sigap-hp.bat`
      (`AKSES_HP_JURI.md`)

---

## Kalau besok service mati (Free plan)

Free plan menghentikan service saat idle/kredit habis. Untuk sidang:

- Buka URL API/Vercel sebelum sidang supaya bangun, **atau**
- Upgrade ke **Hobby $5/bln** untuk selalu hidup selama masa ujian, **atau**
- Gunakan demo lokal (`start-sigap-hp.bat`) sebagai cadangan.

---

## Setelah sidang

1. Railway: ubah `AUTO_SEED` menjadi `false` agar data tidak diimpor ulang.
2. Hentikan service Railway/Vercel bila tidak dipakai (data Posyandu tidak
   seharusnya terus online).
3. Kalau repo Public, pastikan sudah dianonimkan nama anak di seed.

---

## Beda Railway vs Render (untuk laporan)

| Aspek | Railway | Render |
|-------|---------|--------|
| Deploy Docker + root `backend` | Ya | Ya |
| Database PostgreSQL | Satu project, reference variable | Service terpisah |
| Free tier | $5/bulan, sleep saat idle | Sleep setelah 15 menit idle |
| Konfigurasi repo | `railway.toml`/dashboard | `render.yaml` (blueprint) |

Keduanya memakai env yang sama (`DATABASE_URL`, `SECRET_KEY`, `AUTO_SEED`,
`CORS_ORIGINS`), jadi kode tidak perlu diubah lagi.
