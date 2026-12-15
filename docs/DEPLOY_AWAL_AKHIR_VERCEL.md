# Deploy SIGAP dari nol (fokus Vercel + backend alternatif)

## Apakah bisa *hanya* Vercel?

**Tidak untuk proyek ini apa adanya.** Vercel menjalankan **Next.js** (folder `frontend`). **FastAPI**, **Docker**, dan **PostgreSQL** (folder `backend`) **tidak** cocok dijalankan sepenuhnya di Vercel tanpa menulis ulang backend ke API Next.js.

Yang Anda maksud biasanya: **UI di Vercel**, sisanya di layanan gratis lain. Login gagal di Vercel hampir selalu karena:

1. Backend belum **Live** atau URL salah.
2. Variabel **`API_URL`** di Vercel kosong/salah atau belum **Redeploy**.
3. **`CORS_ORIGINS`** di backend tidak memuat URL Vercel.

Panduan ini memakai **Vercel (frontend)** + **Railway (Postgres + API Docker)**. Render boleh diganti karena masalahnya sama: koneksi env/CORS, bukan “Vercel vs Render”.

---

## Ringkasan peran

| Peran | Layanan |
|--------|---------|
| Kode | GitHub (`sigap-balita`) |
| QR sidang (domain GitHub) | **GitHub Pages** (`/docs`) |
| Tampilan web | **Vercel** (root `frontend`) |
| API + database | **Railway** (Docker `backend` + PostgreSQL) |

---

## Langkah 0 — Siapkan repo di GitHub

```powershell
cd C:\Users\Acer\sigap-balita
git add -f backend\seed\Rekap_Posyandu_Kalimas_2026.xlsx
git add .
git commit -m "Siap deploy: seed + konfigurasi"
git push
```

Repo **Private** disarankan jika data Posyandu sensitif.

---

## Langkah 1 — Railway: PostgreSQL

1. Buka https://railway.app → login dengan GitHub.
2. **New Project** → **Provision PostgreSQL**.
3. Klik service Postgres → tab **Connect** / **Variables** → salin **`DATABASE_URL`** (atau connection string yang Railway beri).

Tidak perlu mengubah `postgresql://` manual — kode SIGAP menormalkan ke `postgresql+psycopg://` otomatis.

---

## Langkah 2 — Railway: Web service (FastAPI)

1. Di project yang sama: **+ New** → **GitHub Repo** → pilih **sigap-balita**.
2. Set **Root Directory** / monorepo path ke **`backend`** (di Railway: Settings → buat service dari repo, lalu set working directory ke `backend`).
3. **Builder**: Docker (pakai `backend/Dockerfile` di repo).
4. **Variables** (service API, bukan Postgres):

   | Key | Nilai |
   |-----|--------|
   | `DATABASE_URL` | dari Postgres Railway (reference variable jika tersedia) |
   | `SECRET_KEY` | string acak panjang (32+ karakter) |
   | `AUTO_SEED` | `true` |
   | `CORS_ORIGINS` | `http://localhost:3000` (sementara) |

5. Deploy → tunggu **Success**.
6. **Settings** → **Networking** → **Generate Domain** → salin URL publik, mis. `https://sigap-balita-api-production.up.railway.app`.

### Tes backend (wajib sebelum Vercel)

Browser:

```text
https://DOMAIN-RAILWAY-ANDA/api/v1/health
```

Harus: `"status": "ok"`, `"database": "ok"`.

PowerShell:

```powershell
curl -X POST "https://DOMAIN-RAILWAY-ANDA/api/v1/auth/login" `
  -H "Content-Type: application/json" `
  -d '{"username":"kader","password":"kader123"}'
```

Harus HTTP 200 dan ada `access_token`.

Kalau gagal: buka **Deploy Logs** di Railway (DB URL, build Docker, seed Excel).

---

## Langkah 3 — Vercel: frontend

1. https://vercel.com → login GitHub → **Add New Project** → import **sigap-balita**.
2. **Root Directory**: `frontend`.
3. **Environment Variables** (Production + Preview):

   | Key | Nilai |
   |-----|--------|
   | `API_URL` | `https://DOMAIN-RAILWAY-ANDA` (**tanpa** `/api/v1`) |

4. **Deploy**.
5. Buka URL Vercel → coba login `kader` / `kader123`.

Jika masih error: **Deployments** → **⋯** → **Redeploy** (setelah yakin `API_URL` benar).

File penting: `frontend/next.config.js` mem-proxy `/api/v1/*` ke `${API_URL}/api/v1/*`.

---

## Langkah 4 — CORS (sering terlewat)

Di **Railway** → service API → **Variables** → edit `CORS_ORIGINS`:

```text
https://nama-proyek-anda.vercel.app,https://USERNAME.github.io
```

Ganti dengan URL Vercel dan GitHub Pages Anda. Tanpa spasi aneh. Redeploy otomatis.

Tes login lagi di Vercel.

---

## Langkah 5 — GitHub Pages (untuk QR)

1. Repo GitHub → **Settings** → **Pages** → branch **main**, folder **`/docs`**.
2. Edit `docs/index.html`:
   - `DEMO_URL` = URL Vercel Anda.
   - Ganti placeholder username GitHub.
3. `git add docs/index.html` → commit → push.
4. URL QR: `https://USERNAME.github.io/sigap-balita/`

```powershell
python tools\buat_qr.py "https://USERNAME.github.io/sigap-balita/" qr-sidang-github
```

---

## Checklist sidang

- [ ] `.../api/v1/health` → database ok
- [ ] Login di URL **Vercel** berhasil
- [ ] Dashboard ada data (Excel di repo + `AUTO_SEED=true`)
- [ ] QR github.io membuka redirect ke Vercel
- [ ] Cadangan lokal: `start-sigap-hp.bat` + hotspot (`AKSES_HP_JURI.md`)

---

## Masih mau tetap Render?

Bisa — frontend tetap Vercel. Ikuti `DEPLOY_RENDER.md`. Pola sama: health → `API_URL` → CORS.

---

## Setelah sidang

- `AUTO_SEED=false` di Railway/Render.
- Hapus atau hentikan service cloud jika tidak dipakai.
