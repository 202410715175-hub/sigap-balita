@echo off
rem Jalankan frontend SIGAP BALITA (Next.js, port 3000).
cd /d "%~dp0"

if not exist node_modules (
  echo Memasang dependensi frontend...
  call npm install
)

set "API_URL=http://localhost:8000"

echo.
echo  SIGAP BALITA Web  ->  http://localhost:3000
echo.
call npm run dev
pause
