"""Buat kode QR dari sebuah URL (mis. link repo GitHub) menjadi file SVG/PNG.

Cara pakai (PowerShell / CMD):

    pip install segno
    python tools\\buat_qr.py "https://github.com/USERNAME/sigap-balita"

Hasil: kode-qr.svg (bisa dibuka di Word/PowerPoint/browser dan dicetak),
lalu kode-qr.png untuk ditempel di slide/laporan.

Argumen kedua opsional: nama file keluaran tanpa ekstensi, mis.
    python tools\\buat_qr.py "https://github.com/USERNAME/sigap-balita" qr-skripsi
"""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        print("Contoh: python tools\\buat_qr.py \"https://github.com/USERNAME/sigap-balita\"")
        return 1

    url = sys.argv[1].strip()
    if not url.startswith(("http://", "https://")):
        print("URL harus diawali http:// atau https://")
        return 1

    name = (sys.argv[2] if len(sys.argv) > 2 else "kode-qr").strip()
    if name.endswith((".svg", ".png")):
        name = name.rsplit(".", 1)[0]

    try:
        import segno
    except ImportError:
        print("Paket 'segno' belum terpasang. Jalankan: pip install segno")
        return 1

    out_dir = Path(__file__).resolve().parent.parent
    qr = segno.make(url, error="m")  # error correction sedang, cukup tahan noda
    svg_path = out_dir / f"{name}.svg"
    qr.save(svg_path, scale=6, border=2)

    png_path = out_dir / f"{name}.png"
    try:
        qr.save(png_path, scale=10, border=2)
    except Exception:  # PNG butuh pustaka gambar bila segno tidak mendukung
        png_path = None

    print(f"URL  : {url}")
    print(f"SVG  : {svg_path}")
    if png_path:
        print(f"PNG  : {png_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
