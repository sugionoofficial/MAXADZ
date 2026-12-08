# MAXADZ

Python CLI untuk menguji alur email send-code dan registrasi MaxAdz berdasarkan endpoint yang diberikan.

## Cakupan tahap ini
- Mengirim kode verifikasi ke satu alamat email.
- Operator mengambil OTP dari inbox dan memasukkannya secara manual.
- Operator memasukkan password dan invite code secara manual.
- Registrasi hanya dilakukan setelah konfirmasi eksplisit.
- Satu akun per proses; tidak ada daftar massal, rotasi email, atau otomatisasi pembuatan akun berulang.
- Token yang dikembalikan server tidak dicetak dan tidak disimpan.

## Endpoint yang digunakan
- `POST /api/auth/email/send-code?lang=id` dengan JSON `{"email":"..."}`
- `POST /api/auth/email/register?lang=id` dengan JSON `{"email":"...","password":"...","verificationCode":"...","inviteCode":"..."}`

## Instalasi — PowerShell
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python main.py
```

## Instalasi — Termux
```bash
pkg update
pkg install python
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python main.py
```

## Keamanan
- Jangan commit file `.env`.
- Jangan membagikan password, OTP, cookie, access token, atau refresh token.
- Jangan menonaktifkan kontrol keamanan, CAPTCHA, pembatasan laju, atau verifikasi layanan.
- Jalankan hanya untuk akun dan pengujian yang diotorisasi.
