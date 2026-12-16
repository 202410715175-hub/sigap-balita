# Deploy SIGAP BALITA dengan Supabase (PostgreSQL)

SIGAP memakai **PostgreSQL biasa** lewat SQLAlchemy. [Supabase](https://supabase.com/) menyediakan Postgres terkelola di cloud, jadi Anda bisa:

- **Lokal / sidang:** backend di laptop, database di Supabase (tanpa instal PostgreSQL Windows).
- **Produksi:** frontend di **Vercel**, API di **Railway** atau **Render**, database hanya di **Supabase** (tanpa Postgres bawaan Railway/Render).

Tidak perlu mengubah skema aplikasi: saat API pertama kali jalan, tabel dibuat otomatis (`create_all`) dan seed dijalankan jika `AUTO_SEED=true`.

---

## 1. Buat project Supabase

1. Daftar/login di [supabase.com](https://supabase.com).
2. **New project** → pilih organisasi, nama (mis. `sigap-balita`), password database (simpan di tempat aman).
3. Tunggu sampai status project **Active**.

---

## 2. Ambil connection string

1. Buka project → ikon **Settings** (gear) → **Database**.
2. Di bagian **Connection string**, pilih tab **URI**.
3. Mode yang disarankan untuk **FastAPI SIGAP** (proses API jalan terus):
   - **Session pooler** (host `*.pooler.supabase.com`, port **5432**), atau
   - **Direct connection** (host `db.*.supabase.co`, port **5432**).
4. Salin URI. Contoh bentuknya:
   ```text
   postgresql://postgres.[ref]:[YOUR-PASSWORD]@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres
   ```
5. Ganti `[YOUR-PASSWORD]` dengan password project. Jika password mengandung karakter khusus (`@`, `#`, `%`), **URL-encode** (mis. `@` → `%40`).

> **Hindari Transaction pooler (port 6543)** untuk setup pertama, kecuali Anda sudah paham batasan PgBouncer. Kode sudah menangani port 6543, tapi Session/Direct lebih sederhana untuk demo sidang.

**Jangan** menaruh connection string di frontend Vercel. Hanya service **backend** yang memegang `DATABASE_URL`.

---

## 3. Jalankan backend ke Supabase (laptop Windows)

1. Salin contoh environment:
   ```powershell
   cd C:\Users\Acer\sigap-balita\backend
   copy .env.example .env
   ```
2. Edit `.env`, tempel `DATABASE_URL` dari Supabase, set:
   ```env
   AUTO_SEED=true
   SECRET_KEY=buat-string-acak-panjang
   CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
   ```
3. Pastikan file seed ikut ada:
   `backend\seed\Rekap_Posyandu_Kalimas_2026.xlsx`
4. Jalankan API:
   ```powershell
   .\run-dev.bat
   ```
   `run-dev.bat` mendahului `DATABASE_URL` lokal, jadi untuk Supabase **wajib** pakai `.env` (variabel di `.env` dimuat dulu; bat tidak menimpa bila sudah di-set).

   Atau set manual lalu uvicorn:
   ```powershell
   set DATABASE_URL=postgresql://...
   set AUTO_SEED=true
   python -m uvicorn app.main:app --reload --port 8000
   ```
5. Tes health:
   ```text
   http://localhost:8000/api/v1/health
   ```
   Field `database` harus **`ok`**. Pertama kali bisa 30–90 detik (buat tabel + seed Excel).

6. Frontend (terminal lain):
   ```powershell
   cd ..\frontend
   npm run dev
   ```
   Login: `kader` / `kader123`.

---

## 4. Sambungkan pgAdmin ke Supabase (opsional)

Di **pgAdmin** → Register → Server:

| Tab | Nilai |
|-----|--------|
| Host | host dari URI (mis. `db.xxx.supabase.co` atau pooler) |
| Port | `5432` |
| Database | `postgres` |
| Username | `postgres` atau `postgres.[ref]` (sesuai string Supabase) |
| Password | password project |
| SSL | **Require** |

Setelah connect, schema `public` berisi tabel SIGAP (`users`, `children`, `visits`, dll.) setelah API pernah jalan dengan `AUTO_SEED`.

---

## 5. Produksi: Vercel + API cloud + Supabase

### Database

Hanya Supabase — **tidak** perlu addon Postgres di Railway/Render.

### API (Railway contoh)

1. Deploy service API seperti di `docs/DEPLOY_RAILWAY.md` (**Root Directory** = `backend`).
2. Variables di Railway:
   | Variable | Nilai |
   |----------|--------|
   | `DATABASE_URL` | URI Supabase (Session pooler / Direct) |
   | `SECRET_KEY` | acak panjang |
   | `AUTO_SEED` | `true` (sekali deploy awal; bisa `false` setelah data terisi) |
   | `CORS_ORIGINS` | URL Vercel + `http://localhost:3000` |
3. Generate domain Railway → tes `/api/v1/health`.

### Frontend (Vercel)

- `API_URL` = URL Railway **tanpa** `/api/v1`.
- Redeploy setelah mengubah `API_URL`.

---

## 6. Pemecahan masalah

| Gejala | Kemungkinan | Solusi |
|--------|-------------|--------|
| `database: error: ... SSL` | SSL belum aktif | Pastikan host Supabase; atau set `DATABASE_SSLMODE=require` |
| `password authentication failed` | Password salah / belum di-encode | Reset password di Supabase; encode karakter khusus di URI |
| `Tenant or user not found` (pooler) | Username pooler salah | Pakai username persis dari dashboard (sering `postgres.[ref]`) |
| Health ok, dashboard kosong | Seed gagal / Excel hilang | Pastikan Excel di repo; `AUTO_SEED=true`; lihat log deploy |
| Login Vercel gagal | CORS atau `API_URL` | Perbaiki `CORS_ORIGINS` dan redeploy Vercel |
| Project Supabase “paused” | Free tier idle | Buka dashboard Supabase → **Restore** project |

---

## 7. Keamanan singkat

- Connection string = hak akses penuh ke database. Jangan commit `.env`, jangan taruh di GitHub public.
- Anon/service **API keys** Supabase untuk REST/Realtime; backend SIGAP memakai **URI Postgres**, bukan anon key di frontend.
- Untuk sidang, rotasi password Supabase setelah demo jika string pernah ditampilkan di layar.

---

## 8. Push perubahan ke GitHub

```powershell
cd C:\Users\Acer\sigap-balita
git add backend\app\config.py backend\app\db.py backend\.env.example backend\tests\test_config.py docs\DEPLOY_SUPABASE.md
git commit -m "Dukung database Supabase (SSL, env, panduan deploy)"
git push
```

Setelah itu lanjut deploy API sesuai panduan Railway/Render dengan `DATABASE_URL` Supabase.
