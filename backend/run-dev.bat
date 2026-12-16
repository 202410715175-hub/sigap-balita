@echo off
rem Jalankan backend SIGAP BALITA.
rem Default: PostgreSQL lokal sigap_balita. Untuk Supabase: buat backend\.env dari .env.example
rem (DATABASE_URL di .env dimuat saat aplikasi start; jangan ditimpa di bawah).
cd /d "%~dp0"

if not exist .venv (
  echo Membuat virtual environment...
  python -m venv .venv
)

.venv\Scripts\python.exe -m pip install -q -r requirements.txt

if not exist .env (
  set "DATABASE_URL=postgresql+psycopg://postgres:admin123@localhost:5432/sigap_balita"
  set "AUTO_SEED=true"
  set "CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000"
)

echo.
echo  SIGAP BALITA API  ->  http://localhost:8000/docs
if exist .env (
  echo  Database           ->  dari file .env (mis. Supabase)
) else (
  echo  Database           ->  PostgreSQL localhost:5432 / sigap_balita
)
echo.
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
