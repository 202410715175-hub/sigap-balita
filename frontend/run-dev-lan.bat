@echo off
setlocal EnableDelayedExpansion
rem Frontend SIGAP BALITA — bisa dibuka dari HP (WiFi yang sama).
cd /d "%~dp0"

if not exist node_modules (
  echo Memasang dependensi frontend...
  call npm install
)

set "API_URL=http://127.0.0.1:8000"

for /f "delims=" %%i in ('python "%~dp0..\tools\ip_lan.py"') do set "LAN=%%i"

echo.
echo  SIGAP BALITA Web (LAN)  ->  http://!LAN!:3000
echo  Backend (laptop saja)   ->  http://127.0.0.1:8000
echo.
call npm run dev:lan
pause
