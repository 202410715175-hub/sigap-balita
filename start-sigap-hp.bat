@echo off
rem ============================================================
rem  SIGAP BALITA — mode demo untuk HP juri (scan QR)
rem  WiFi: laptop + HP harus satu jaringan (atau hotspot laptop)
rem ============================================================
setlocal EnableDelayedExpansion
set ROOT=%~dp0

for /f "delims=" %%i in ('python "%ROOT%tools\ip_lan.py"') do set "LAN=%%i"

echo [1/3] Backend API (localhost, diproxy oleh Next.js)...
start "SIGAP API :8000" cmd /k call "%ROOT%backend\run-dev.bat"

echo [2/3] Frontend untuk LAN (0.0.0.0:3000)...
start "SIGAP Web LAN :3000" cmd /k call "%ROOT%frontend\run-dev-lan.bat"

echo Menunggu server siap...
start "" /b python "%ROOT%wait_and_open.py"

echo [3/3] Membuat QR demo...
python "%ROOT%tools\buat_qr_demo.py"
if exist "%ROOT%qr-demo-juri.png" (
  start "" "%ROOT%qr-demo-juri.png"
)

echo.
echo   Dari HP juri  : http://!LAN!:3000
echo   Dari laptop    : http://localhost:3000
echo   QR cetak/slide : %ROOT%qr-demo-juri.png
echo   Akun demo      : kader / kader123
echo.
echo   Pastikan Windows Firewall mengizinkan Node.js (jaringan privat).
pause
