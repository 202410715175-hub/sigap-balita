"""Tunggu backend & frontend siap, lalu buka browser ke http://localhost:3000.

Dipakai oleh start-sigap.bat: dijalankan di latar belakang supaya browser
terbuka setelah server benar-benar menerima permintaan (bukan sekadar timer).
"""

from __future__ import annotations

import sys
import time
import urllib.error
import urllib.request
import webbrowser

BACKEND = "http://127.0.0.1:8000/api/v1/health"
FRONTEND = "http://127.0.0.1:3000"
TIMEOUT_SECONDS = 300


def is_up(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return 200 <= response.status < 500
    except (urllib.error.URLError, OSError, ValueError):
        return False


def main() -> int:
    started = time.time()
    while time.time() - started < TIMEOUT_SECONDS:
        if is_up(BACKEND) and is_up(FRONTEND):
            print("Server siap:", FRONTEND)
            webbrowser.open(FRONTEND)
            return 0
        time.sleep(2)
    print("Waktu tunggu habis. Periksa jendela SIGAP API dan SIGAP Web.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
