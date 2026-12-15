# Deploy backend SIGAP ke Render (sampai login Vercel berhasil)

Frontend di **Vercel** mem-proxy `/api/v1/*` ke backend lewat variabel **`API_URL`**. Kalau backend belum jalan di Render, gejala tipikal: halaman login terbuka, lalu **error network / 502 / gagal login**.

Urutan yang benar: **Postgres Render → Web Service (Docker) → tes health → set `API_URL` di Vercel → set `CORS_ORIGINS` di Render → redeploy keduanya bila perlu**.

---

## Prasyarat

1. Repo **`sigap-balita`** sudah di GitHub (push dari laptop).
2. Akun https://render.com (login dengan GitHub).
3. File seed Excel **ikut di repo** (untuk data Posyandu di demo):

   ```powershell
   cd C:\Users\Acer\sigap-balita
   git add -f backend\seed\Rekap_Posyandu_Kalimas_2026.xlsx
   git commit -m "Sertakan seed Posyandu untuk deploy Render"
   git push
   ```

   Tanpa file ini, `AUTO_SEED` tetap membuat akun demo (`kader` / `kader123`) dan aturan, tapi **dashboard kosong**.

---

## Opsi 1 — Blueprint (disarankan, sekali klik)

1. Render → **New +** → **Blueprint**.
2. Connect repository **sigap-balita** → branch **main**.
3. Render membaca `render.yaml` di root repo → create **PostgreSQL** + **Web Service**.
4. Tunggu deploy Web Service status **Live** (pertama bisa 5–10 menit).
5. Buka tab Web Service → salin **URL** atas (mis. `https://sigap-balita-api.onrender.com`).
6. Lanjut ke bagian **Tes & sambungkan Vercel** di bawah.

---

## Opsi 2 — Manual (langkah demi langkah)

### Langkah 1 — Database PostgreSQL

1. **New +** → **PostgreSQL**.
2. Name: `sigap-db` (bebas).
3. Region: pilih yang dekat (Singapore jika ada).
4. Plan: **Free**.
5. **Create Database**.
6. Di halaman database, tab **Info**:
   - Salin **Internal Database URL** (untuk Web Service di Render **pakai yang ini**, bukan External).
   - Boleh paste mentah (`postgresql://...`); kode sudah mengubahnya ke `postgresql+psycopg://` otomatis.

### Langkah 2 — Web Service (FastAPI Docker)

1. **New +** → **Web Service** → pilih repo **sigap-balita**.
2. Setting:

   | Field | Nilai |
   |--------|--------|
   | Name | `sigap-balita-api` |
   | Region | sama dengan DB |
   | Branch | `main` |
   | Root Directory | `backend` |
   | Runtime | **Docker** |
   | Instance Type | Free |

3. **Environment Variables** (Add Environment Variable):

   | Key | Nilai |
   |-----|--------|
   | `DATABASE_URL` | Internal Database URL dari Langkah 1 |
   | `SECRET_KEY` | string acak panjang (mis. 32+ karakter) |
   | `AUTO_SEED` | `true` |
   | `CORS_ORIGINS` | sementara `http://localhost:3000` (diperbarui setelah Vercel) |

4. **Advanced** → Health Check Path: `/api/v1/health` (opsional tapi membantu).
5. **Create Web Service** → tunggu build + deploy.

### Langkah 3 — Cek log kalau gagal

Tab **Logs**. Masalah umum:

| Gejala di log | Solusi |
|---------------|--------|
| `connection refused` / `could not connect` ke DB | Pastikan `DATABASE_URL` = **Internal** URL, service & DB satu region. |
| `password authentication failed` | Salin ulang URL dari dashboard DB (jangan ada spasi). |
| Container exited / tidak Live | Pastikan `Dockerfile` memakai `PORT` (sudah di repo); trigger **Manual Deploy** setelah `git pull` terbaru. |
| Seed error file Excel | Push file `backend/seed/Rekap_Posyandu_Kalimas_2026.xlsx` ke GitHub (`git add -f`). |

---

## Tes & sambungkan Vercel

Ganti `API_BASE` dengan URL Web Service Anda (**tanpa** `/api/v1` di akhir).

### A. Backend hidup

Buka di browser:

```text
https://API_BASE/api/v1/health
```

Harus JSON mirip: `"status": "ok"`, `"database": "ok"`. Jika `degraded` atau sleep: tunggu 30–60 detik (free tier) lalu refresh.

### B. Login API langsung

```powershell
curl -X POST "https://API_BASE/api/v1/auth/login" ^
  -H "Content-Type: application/json" ^
  -d "{\"username\":\"kader\",\"password\":\"kader123\"}"
```

Harus `200` dan ada `access_token`.

### C. Vercel

1. https://vercel.com → project **sigap-balita** → **Settings** → **Environment Variables**.
2. `API_URL` = `https://API_BASE` (contoh: `https://sigap-balita-api.onrender.com`).
3. **Deployments** → **Redeploy** (wajib setelah ubah env).
4. Buka URL Vercel → login `kader` / `kader123`.

### D. CORS (wajib setelah punya URL Vercel)

1. Render → Web Service → **Environment**.
2. Edit `CORS_ORIGINS`:

   ```text
   https://NAMA-PROYEK.vercel.app,https://USERNAME.github.io
   ```

   Ganti dengan URL Vercel dan GitHub Pages Anda. Tanpa koma spasi berlebih.
3. **Save** (Render redeploy otomatis).
4. Tes login lagi di Vercel.

---

## Checklist sebelum sidang

- [ ] `.../api/v1/health` → ok
- [ ] Login `kader` di **Vercel** berhasil
- [ ] Dashboard menampilkan data (Excel ada di repo + `AUTO_SEED=true`)
- [ ] 2–3 menit sebelum demo: buka health + login sekali (bangunkan free tier)
- [ ] `docs/index.html` → `DEMO_URL` = URL Vercel; QR github.io sudah diuji

---

## Setelah sidang

- `AUTO_SEED` bisa `false` agar restart tidak mengulang impor.
- Matikan atau hapus service Render/Vercel jika tidak dipakai (data demo online).

Lihat juga: `SIDANG_PAKAI_GITHUB.md` (alur lengkap GitHub Pages + Vercel + Render).
