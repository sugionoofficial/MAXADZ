# MAXADZ

Python CLI untuk pengujian akun MaxAdz dan pencatatan metadata akun QA lokal.

## Menu awal
- Login akun tersimpan
- Register akun baru
- Lihat daftar akun
- Keluar

Saat login, pilih satu akun dari daftar SQLite, masukkan password secara manual, lalu aplikasi login. Password tidak disimpan. Setelah login, aplikasi menampilkan email dan credit, menawarkan klaim harian dengan konfirmasi `y/n`, lalu mengambil dan menampilkan credit terbaru.

Setelah registrasi sukses, token sesi dipakai sementara untuk menawarkan klaim harian dan membaca credit. Email dan metadata akun disimpan ke SQLite.

## Endpoint
- `POST /api/auth/email/send-code?lang=id`
- `POST /api/auth/email/register?lang=id`
- `POST /api/auth/email/login?lang=id`
- `POST /api/marketing/activity/DAILY_LOGIN/claim?lang=id`
- `GET /api/points/balance?lang=id`
- `POST /api/auth/refresh?lang=id` (retry setelah HTTP 401)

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
- Access/refresh token hanya berada di memori proses; jangan bagikan token.
- Jalankan hanya untuk akun yang diotorisasi. Satu akun diproses per sesi; tidak ada loop claim lintas akun.
- Jangan melewati CAPTCHA, verifikasi, rate limit, atau kontrol anti-abuse.
