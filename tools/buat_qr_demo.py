"""Buat QR untuk demo ujian: HP juri buka aplikasi web SIGAP BALITA.

Tanpa argumen: pakai http://IP_LAN:3000 (WiFi sama dengan laptop demo).
Dengan argumen URL: pakai link apa pun (mis. tunnel ngrok).

    python tools\\buat_qr_demo.py
    python tools\\buat_qr_demo.py "https://xxxx.ngrok-free.app"
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ip_lan import lan_ipv4  # noqa: E402


def main() -> int:
    root = Path(__file__).resolve().parent.parent

    if len(sys.argv) >= 2 and sys.argv[1].strip():
        url = sys.argv[1].strip()
    else:
        url = f"http://{lan_ipv4()}:3000"

    if not url.startswith(("http://", "https://")):
        print("URL harus diawali http:// atau https://")
        return 1

    try:
        import segno
    except ImportError:
        print("Paket segno belum ada. Jalankan: pip install segno")
        return 1

    name = "qr-demo-juri"
    if len(sys.argv) >= 3:
        name = sys.argv[2].strip().removesuffix(".svg").removesuffix(".png")

    qr = segno.make(url, error="m")
    svg = root / f"{name}.svg"
    png = root / f"{name}.png"
    qr.save(svg, scale=6, border=2)
    try:
        qr.save(png, scale=10, border=2)
    except Exception:
        png = None

    print("")
    print("=== QR DEMO SIGAP BALITA ===")
    print(f"URL untuk juri : {url}")
    print(f"File QR (SVG)  : {svg}")
    if png:
        print(f"File QR (PNG)  : {png}")
    print("")
    print("Ceklist:")
    print("  1. Laptop dan HP juri satu WiFi (hotspot laptop juga boleh).")
    print("  2. Jalankan start-sigap-hp.bat sebelum sidang.")
    print("  3. Izinkan Node.js di firewall jaringan privat bila Windows bertanya.")
    print("  4. Tempel qr-demo-juri.png di slide atau cetak.")
    print("")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
