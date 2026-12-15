@echo off
rem ============================================================
rem  SIGAP BALITA - jalan satu klik (Windows)
rem  Backend  : FastAPI  -> http://localhost:8000  (PostgreSQL)
rem  Frontend : Next.js  -> http://localhost:3000
rem  Prasyarat: Python 3.11+, Node.js 20+, PostgreSQL 17 (database sigap_balita)
rem ============================================================
setlocal
set ROOT=%~dp0

echo [1/2] Menyiapkan backend FastAPI (PostgreSQL sigap_balita)...
start "SIGAP API :8000" cmd /k call "%ROOT%backend\run-dev.bat"

echo [2/2] Menyiapkan frontend Next.js...
start "SIGAP Web :3000" cmd /k call "%ROOT%frontend\run-dev.bat"

echo.
echo Menunggu server siap (sekali pertama bisa 1-3 menit karena memasang dependensi)...
echo Browser akan terbuka sendiri setelah backend dan frontend siap.
start "" /b python "%ROOT%wait_and_open.py"

echo.
echo   Web      : http://localhost:3000
echo   API docs : http://localhost:8000/docs
echo   Database : PostgreSQL localhost:5432 / sigap_balita
echo.
echo   Akun demo: kader / kader123   (lihat README.md untuk akun lain)
echo.
pause
