# Panduan Menyiapkan Proyek SIGAP BALITA di GitHub

Panduan ini untuk Windows + PowerShell. Sekali siap, link GitHub bisa dijadikan
kode QR untuk penguji.

---

## 0. Prasyarat

1. **Git for Windows** sudah terpasang. Cek di PowerShell:

   ```powershell
   git --version
   ```

   Kalau muncul angka versi (mis. `git version 2.45...`), lanjut. Kalau belum,
   unduh dari https://git-scm.com/download/win lalu install (pilihan bawaan
   sudah benar).
2. **Akun GitHub** di https://github.com.

3. Set identitas commit (sekali saja di komputer ini):

   ```powershell
   git config --global user.name "Nama Anda"
   git config --global user.email "email@anda.com"
   ```

---

## 1. Penting: repo Private dulu, bukan Public

File `backend/seed/Rekap_Posyandu_Kalimas_2026.xlsx` memuat **nama asli 28
anak balita** Posyandu Kalimas, dan database demo memakai nama itu. Proposal
Anda sendiri (NFR-06, UU PDP No. 27/2022) menjanjikan minimisasi data pribadi
anak. Repo **Public** berarti siapa pun bisa mengunduh nama-nama itu.

Pilihan yang aman:

- **Repo Private** (paling gampang) lalu **undang akun GitHub dosen/penguji**
  sebagai Collaborator — mereka tetap bisa membuka lewat QR/login GitHub.
- Atau kalau memang harus Public: ganti dulu nama asli di
  `backend/app/seed.py` (bagian `SEX_ASSUMPTION`) dan di file Excel seed
  menjadi inisial (mis. `Anak 01`), baru jadikan Public.

---

## 2. Buat repository di GitHub (lewat browser)

1. Buka https://github.com → tombol **+** pojok kanan atas → **New repository**.
2. Isi:
   - **Repository name**: `sigap-balita`
   - **Description**: `Sistem pakar rekomendasi tata laksana balita berisiko stunting (FastAPI + Next.js + PostgreSQL)`
   - **Visibility**: pilih **Private**
   - **JANGAN** centang "Add a README file", ".gitignore", atau "Choose a license"
     (repo harus kosong supaya push dari laptop tidak bentrok).
3. Klik **Create repository**.
4. Di halaman berikutnya akan tampil URL seperti:
   `https://github.com/USERNAME/sigap-balita.git`
   Biarkan halaman itu terbuka.

### Undang penguji/dosen sebagai Collaborator (kalau Private)

Di repository → **Settings** → **Collaborators and teams** → **Add people**
(Collaborators) → masukkan username GitHub dosen → kirim undangan. Mereka
harus menerima undangan (email/GitHub notif) sebelum bisa membuka link.

---

## 3. Kirim proyek dari laptop ke GitHub (PowerShell)

Buka PowerShell, lalu:

```powershell
cd C:\Users\Acer\sigap-balita
git init
git status
```

**Periksa output `git status`.** Pastikan yang muncul hanya file proyek
(README.md, backend/app, frontend/app, docs, tools, start-sigap.bat, dll) dan
**TIDAK ada** `node_modules`, `.next`, `.venv`, file `*.db`, atau `.env`.
Ini karena `.gitignore` sudah mengabaikannya.

Kalau `git status` masih menampilkan `node_modules` atau `.venv`, hentikan
dan jangan lanjut — lihat bagian "Kalau tidak sengaja terlanjur" di bawah.

Lanjutkan:

```powershell
git add .
git commit -m "SIGAP BALITA: prototipe sistem pakar rekomendasi tata laksana"
git branch -M main
git remote add origin https://github.com/USERNAME/sigap-balita.git
git push -u origin main
```

Ganti `USERNAME` dengan nama akun GitHub Anda (sama persis dengan URL di
halaman repo).

Saat `git push` pertama, akan muncul jendela **Git Credential Manager** →
pilih **Sign in with your browser** → login GitHub → **Authorize**. Setelah
itu push selesai dan refresh halaman repo: semua file sudah tampil.

### Kalau muncul error

| Pesan | Artinya / cara |
|---|---|
| `remote origin already exists` | Jalankan `git remote set-url origin https://github.com/USERNAME/sigap-balita.git` |
| `repository not found` | Periksa ejaan `USERNAME/sigap-balita` dan pastikan repo sudah dibuat |
| `failed to push some refs` / `rejected` | Repo di GitHub tidak kosong (ada README). Pilih: buat repo baru tanpa centang README, atau jalankan `git pull origin main --allow-unrelated-histories` lalu push lagi |
| `Authentication failed` | Ketik ulang `git push`, login ulang lewat browser; atau buat Personal Access Token di GitHub → Settings → Developer settings → Tokens (classic), lalu pakai token sebagai password saat diminta |

---

## 4. Rapikan halaman repo (opsional tapi bagus untuk penilaian)

Di halaman repository GitHub:

1. **README** sudah tampil otomatis di halaman depan (dari `README.md` Anda —
   berisi cara jalan, akun demo, pemetaan FR/NFR, hasil 100 tes).
2. Klik ikon **pensil** di kanan atas kotak About → isi **Description** dan
   **Topics**: ketik salah satu lalu tekan Enter, tambahkan:
   `sistem-pakar`, `stunting`, `balita`, `fastapi`, `nextjs`, `postgresql`,
   `who-growth-standard`, `forward-chaining`.
3. **Settings → Rules**: tidak perlu untuk demo kampus.
4. **Settings → Pages**: tidak perlu diaktifkan (aplikasi ini butuh backend
   FastAPI + PostgreSQL, bukan situs statis).
5. **Releases**: bila diminta arsip — di halaman repo klik **Releases** →
   **Draft a new release** → tag `v1.0.0` → judul "Prototipe SIGAP BALITA" →
   publish. Ini memberi URL unduhan ZIP yang rapi (tanpa `node_modules`).

---

## 5. Membuat kode QR dari link repo

Setelah repo jadi, salin URL-nya (mis. `https://github.com/USERNAME/sigap-balita`)
lalu di PowerShell:

```powershell
cd C:\Users\Acer\sigap-balita
python -m pip install segno
python tools\buat_qr.py "https://github.com/USERNAME/sigap-balita" qr-skripsi
```

Akan muncul `qr-skripsi.svg` dan `qr-skripsi.png` di folder `sigap-balita`.
Masukkan SVG ke Word/PowerPoint (Insert → Pictures) atau PNG ke slide.
QR untuk link lain (video demo YouTube *unlisted*, laporan PDF Google Drive
yang di-share "anyone with the link") caranya sama — ganti URL-nya saja.

> Catatan: QR ke `http://localhost:3000` tidak bisa dipakai orang lain —
> localhost di HP penguji adalah HP itu sendiri. QR harus mengarah ke URL
> publik. Untuk repo Private, penguji perlu login GitHub dan sudah diundang
> sebagai Collaborator.

---

## 6. Kalau tidak sengaja terlanjur commit `node_modules` / `.venv`

Masih bisa dibersihkan sebelum push:

```powershell
git rm -r --cached node_modules frontend/node_modules backend/.venv frontend/.next
git rm --cached backend/sigap_balita.db
git commit -m "Hapus artefak build dari index"
```

Kalau sudah terlanjur di-push: hapus folder `.git` lalu ulangi langkah 3
(`git init` → `git add .` → commit → remote → push --force). Karena repo
baru, `--force` aman:

```powershell
Remove-Item -Recurse -Force .git
git init
git add .
git commit -m "SIGAP BALITA: prototipe sistem pakar rekomendasi tata laksana"
git branch -M main
git remote add origin https://github.com/USERNAME/sigap-balita.git
git push -u origin main --force
```

---

## 7. Alternatif tanpa terminal: GitHub Desktop

Bila lebih suka klik-klik: install **GitHub Desktop** (https://desktop.github.com),
login, **File → Add local repository** → pilih `C:\Users\Acer\sigap-balita` →
**Create repository** (bila belum) atau **Publish repository**:
- Name `sigap-balita`
- Hilangkan centang **"Keep this code private"** hanya bila Anda sudah
  menganonimkan nama anak; biarkan tercentang untuk Private.
- Centang "Initialize with a README": **jangan**.
- Publish → selesai.

Di GitHub Desktop juga bisa mengundang collaborator lewat menu **Repository →
Repository settings → Collaborators**.
