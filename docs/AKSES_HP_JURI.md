# Akses SIGAP BALITA dari HP (juri scan QR)

Aplikasi dirancang agar **API dipanggil lewat Next.js** (`/api/v1/...`), jadi HP cukup membuka **satu alamat web** di port 3000. Backend tetap hanya di laptop (`127.0.0.1:8000`).

---

## Cara tercepat (sidang di ruangan, WiFi kampus / hotspot)

1. Pasang sekali: `pip install segno`
2. Double-click **`start-sigap-hp.bat`** (bukan `start-sigap.bat` biasa).
3. Bila Windows meminta firewall → **Izinkan** untuk **Node.js** pada **jaringan privat**.
4. File **`qr-demo-juri.png`** dibuat di folder proyek; tempel di slide atau cetak.
5. Juri: nyalakan WiFi (sama dengan laptop Anda), scan QR, login `kader` / `kader123`.

Uji dari HP Anda sendiri dulu: buka `http://IP_LAN:3000` (IP terlihat di jendela CMD frontend atau di output skrip QR).

### Hotspot dari laptop

Jika WiFi ruangan tidak boleh HP tamu: aktifkan **Mobile hotspot** Windows, juri connect ke hotspot itu, lalu jalankan lagi `start-sigap-hp.bat` (IP bisa berubah — buat ulang QR dengan `python tools\buat_qr_demo.py`).

### Firewall manual (jika HP tidak bisa connect)

PowerShell **as Administrator** (sesuaikan path Node jika perlu):

```powershell
New-NetFirewallRule -DisplayName "SIGAP Next 3000" -Direction Inbound -Protocol TCP -LocalPort 3000 -Action Allow -Profile Private
```

---

## Buat ulang QR saja

```powershell
cd C:\Users\Acer\sigap-balita
python tools\buat_qr_demo.py
```

Untuk URL tunnel (lihat bagian di bawah):

```powershell
python tools\buat_qr_demo.py "https://xxxx.ngrok-free.app"
```

---

## Juri tidak satu WiFi (internet publik)

WiFi LAN tidak bisa dipakai. Gunakan **tunnel** ke port 3000 (bukan 8000):

1. Pasang [ngrok](https://ngrok.com/) atau pakai Cloudflare Tunnel.
2. Jalankan `start-sigap-hp.bat` (atau minimal backend + frontend LAN).
3. Di terminal lain: `ngrok http 3000` → salin URL `https://....`
4. `python tools\buat_qr_demo.py "https://...."`

**Catatan privasi:** tunnel mengexpose demo ke internet — matikan setelah sidang. Untuk skripsi dengan data Posyandu, prioritaskan **Private GitHub** + demo **LAN/hotspot**, bukan public tunnel berdurasi lama.

---

## QR vs GitHub

| Tujuan | QR mengarah ke |
|--------|----------------|
| Juri **pakai aplikasi** di HP | `http://IP:3000` atau URL ngrok → `start-sigap-hp.bat` |
| Juri **kloning / review kode** | `https://github.com/.../sigap-balita` → `tools\buat_qr.py` |

Keduanya bisa ada di slide (dua QR berlabel).

---

## Troubleshooting

| Gejala | Solusi |
|--------|--------|
| HP loading terus | Pastikan `start-sigap-hp.bat` jalan; cek jendela CMD tidak error. |
| "Tidak dapat menghubungi server" | Backend mati atau frontend bukan mode LAN — tutup semua CMD, jalankan ulang `start-sigap-hp.bat`. |
| IP berubah | Setelah ganti WiFi/hotspot, jalankan lagi `python tools\buat_qr_demo.py`. |
| HTTPS ngrok halaman peringatan | Juri tap **Visit Site** (layar gratis ngrok). |
