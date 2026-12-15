"""Cetak alamat IPv4 WiFi/LAN laptop (satu baris, untuk skrip .bat)."""

from __future__ import annotations

import socket


def lan_ipv4() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except OSError:
        return "127.0.0.1"


if __name__ == "__main__":
    print(lan_ipv4())
