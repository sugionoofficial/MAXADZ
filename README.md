# MAXADZ

Python CLI untuk pengujian akun MaxAdz dan pencatatan metadata akun QA lokal.

## Menu awal
- Login akun tersimpan
- Register akun baru
- Lihat daftar akun
- Generate image
- Keluar

Saat login, pilih satu akun dari daftar SQLite, masukkan password secara manual, lalu aplikasi login. Password tidak disimpan. Setelah login, aplikasi menampilkan email dan credit, menawarkan klaim harian dengan konfirmasi `y/n`, lalu mengambil dan menampilkan credit terbaru.

Setelah login atau registrasi, refresh token disimpan melalui OS credential manager menggunakan paket `keyring` (Windows Credential Manager pada Windows). Token tidak disimpan sebagai teks biasa di SQLite. Pada menu Generate Image, pilih akun tersimpan; aplikasi mencoba memulihkan sesi dengan refresh token terlebih dahulu dan hanya meminta password jika sesi tidak dapat diperbarui. Jika server merotasi refresh token, token baru disimpan kembali.


## Generate image
Pilih menu `Generate image`, pilih akun dari daftar akun tersimpan, lalu konfirmasi pengiriman. Sesi dipulihkan otomatis menggunakan refresh token yang tersimpan aman di OS credential manager. Jika token sudah kedaluwarsa atau dicabut oleh server, aplikasi meminta login ulang.

Parameter default mengikuti contoh request:
- `mode=1`
- `modelId=36`
- `ratio=9:16`
- `quality=1K`
- `templateId=2126235932727922689`

Setelah submit, CLI memeriksa `GET /api/creation/{recordId}?lang=id` setiap 5 detik. Status diperbarui pada baris terminal yang sama. Saat `resultUrl` tersedia, URL hasil ditampilkan. Tekan `Ctrl+C` untuk menghentikan pemantauan; tugas yang sudah diterima server mungkin tetap berjalan.

## Endpoint
- `POST /api/auth/email/send-code?lang=id`
- `POST /api/auth/email/register?lang=id`
- `POST /api/auth/email/login?lang=id`
- `POST /api/marketing/activity/DAILY_LOGIN/claim?lang=id`
- `GET /api/points/balance?lang=id`
- `POST /api/auth/refresh?lang=id` (retry setelah HTTP 401)
- `POST /api/creation/submit?lang=id`
- `GET /api/creation/{recordId}?lang=id`

## Instalasi PowerShell
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python main.py
```

## Instalasi Termux
```bash
pkg update
pkg install python
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python main.py
```

Database `maxadz_accounts.db` dibuat otomatis. Jika Anda sudah memakai database dari versi sebelumnya, tabel akun tetap kompatibel.

## Keamanan
- SQLite menyimpan email, user ID, credit terakhir, dan status claim.
- Password diminta saat login dan tidak disimpan.
- Refresh token disimpan di OS credential manager melalui `keyring`; access token hanya berada di memori proses. Jangan bagikan token.
- Masa berlaku refresh token ditentukan server MAXADZ; aplikasi tidak dapat membuat token berlaku selamanya.
- Jalankan hanya untuk akun yang diotorisasi. Satu akun diproses per sesi; tidak ada loop claim lintas akun.
- Jangan melewati CAPTCHA, verifikasi, rate limit, atau kontrol anti-abuse.
