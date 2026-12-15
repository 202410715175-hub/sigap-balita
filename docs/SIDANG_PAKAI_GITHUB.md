# Sidang wajib pakai GitHub (QR bisa, aplikasi tetap jalan)

Kampus biasanya minta **GitHub** untuk kode dan **QR** yang bisa discan juri. GitHub **tidak** bisa menjalankan FastAPI + PostgreSQL di dalam repo, tapi Anda tetap bisa memenuhi aturan dengan pola ini:

| Peran | Layanan |
|--------|---------|
| Kode, histori, README | **GitHub** (repo `sigap-balita`) |
| **URL untuk QR** (resmi dari GitHub) | **GitHub Pages** → `https://USERNAME.github.io/sigap-balita/` |
| Aplikasi web + API + database | **Vercel** (frontend) + **Railway** atau **Render** (backend + Postgres) — lihat `DEPLOY_AWAL_AKHIR_VERCEL.md` |

Juri scan QR → halaman Pages (masih domain GitHub) → diarahkan ke aplikasi demo.

---

## Bagian A — Repo sudah di GitHub

Ikuti `GITHUB_SETUP.md` sampai `git push` berhasil.

---

## Bagian B — Aktifkan GitHub Pages (ini yang untuk QR)

1. Di repo: **Settings** → **Pages**.
2. **Build and deployment** → Source: **Deploy from a branch**.
3. Branch: **main**, folder: **/docs**.
4. Save. Tunggu 1–3 menit.
5. URL jadi: `https://USERNAME.github.io/sigap-balita/`  
   (ganti `USERNAME` dan pastikan nama repo `sigap-balita`.)

**QR sidang** (setelah Bagian D selesai):

```powershell
python tools\buat_qr.py "https://USERNAME.github.io/sigap-balita/" qr-sidang-github
```

---

## Bagian C — Deploy backend + database (Render, gratis tier)

**Panduan lengkap + troubleshooting:** `docs/DEPLOY_RENDER.md` (disarankan dibuka di samping ini).

Ringkas:

1. Push seed Excel ke GitHub (`git add -f backend/seed/Rekap_Posyandu_Kalimas_2026.xlsx`) agar dashboard demo terisi.
2. Render → **Blueprint** dari repo (file `render.yaml`) **atau** manual Postgres + Web Service Docker, root `backend`.
3. `DATABASE_URL` = **Internal Database URL** dari Postgres (boleh `postgresql://...`; app mengubah ke psycopg otomatis).
4. Env wajib: `SECRET_KEY`, `AUTO_SEED=true`, `CORS_ORIGINS` (sementara localhost; diperbarui setelah Vercel).
5. URL API, mis. `https://sigap-balita-api.onrender.com` → tes `.../api/v1/health` dan login API (lihat `DEPLOY_RENDER.md`).
6. Set `API_URL` di Vercel ke URL itu, redeploy frontend, lalu isi `CORS_ORIGINS` dengan URL Vercel + github.io.

Catatan: tier gratis Render bisa **sleep**; buka health sekali 1–2 menit sebelum sidang agar bangun.

---

## Bagian D — Deploy frontend (Vercel, dari GitHub)

1. https://vercel.com → login GitHub → **Add New Project** → import **sigap-balita**.
2. **Root Directory**: `frontend`.
3. **Environment Variables**:
   - `API_URL` = `https://sigap-balita-api.onrender.com` (URL Render langkah C6, **tanpa** `/api/v1`).
4. Deploy. Dapat URL mis. `https://sigap-balita.vercel.app`.
5. Tes login `kader` / `kader123` di URL Vercel.
6. Kembali ke **Render** → Web Service → Environment → perbarui:
   - `CORS_ORIGINS` = `https://sigap-balita.vercel.app,https://USERNAME.github.io`
   - Redeploy backend.

---

## Bagian E — Sambungkan Pages ke aplikasi

1. Edit `docs/index.html` di laptop:
   - `DEMO_URL` → URL Vercel Anda.
   - Ganti `GANTI-USERNAME` di link GitHub dengan username Anda.
2. Commit & push:

```powershell
cd C:\Users\Acer\sigap-balita
git add docs/index.html
git commit -m "Pages: arahkan QR sidang ke demo Vercel"
git push
```

3. Tunggu Pages rebuild (1–2 menit). Buka `https://USERNAME.github.io/sigap-balita/` — harus loncat ke demo.

4. Buat ulang QR ke URL **github.io** (Bagian B).

---

## Kalau dosen bilang QR harus `github.com/...` (bukan Pages)

- QR ke `https://github.com/USERNAME/sigap-balita` hanya membuka **kode**, bukan aplikasi jalan.
- Di **README** bagian paling atas, tambahkan satu baris tegas:
  **Demo langsung:** [https://USERNAME.github.io/sigap-balita/](https://USERNAME.github.io/sigap-balita/)
- Di slide: QR ke **github.io** (demo) + QR opsional ke **github.com** (repo).

---

## Privasi data Posyandu

Repo **Private** + undang juri sebagai Collaborator. Demo online mengekspose data seed ke internet — untuk sidang pertimbangkan repo private dan matikan Render/Vercel setelah ujian, atau anonimkan nama di seed dulu.

---

## Cadangan jika internet jelek

Tetap siapkan `start-sigap-hp.bat` + WiFi/hotspot lokal (`AKSES_HP_JURI.md`) sebagai backup.
