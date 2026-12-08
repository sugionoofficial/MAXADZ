# MAXADZ

CLI Python untuk pengujian alur autentikasi MaxAdz dan pencatatan akun QA lokal.

## Fitur
- Kirim kode email dan registrasi satu akun QA per proses.
- OTP, password, dan invite code dimasukkan manual.
- Setelah registrasi berhasil, operator dapat memilih klaim harian dengan konfirmasi `y/n`.
- Setelah klaim berhasil/gagal/dilewati, aplikasi mencoba membaca balance dan menampilkan email.
- Riwayat email, user ID, balance terakhir, dan status klaim disimpan di SQLite.
- Access/refresh token hanya berada di memori selama proses; password, OTP, dan token tidak disimpan.
- Menu riwayat untuk melihat data SQLite.

## Endpoint
- `POST /api/auth/email/send-code?lang=id`
- `POST /api/auth/email/register?lang=id`
- `POST /api/marketing/activity/DAILY_LOGIN/claim?lang=id`
- `GET /api/points/balance?lang=id`
- `POST /api/auth/refresh?lang=id` (dipakai ulang jika access token mendapat HTTP 401)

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

Database `maxadz_accounts.db` dibuat otomatis di folder proyek.

## Keamanan dan batas penggunaan
- Database hanya menyimpan metadata; tidak menyimpan password, OTP, access token, atau refresh token.
- Jangan commit file `.env` atau database lokal yang berisi data akun.
- Jalankan hanya untuk akun dan pengujian yang diotorisasi.
- Tidak ada loop pendaftaran massal atau otomasi pengumpulan bonus/referral lintas akun.
- Jangan melewati CAPTCHA, verifikasi, rate limit, atau kontrol anti-abuse.
