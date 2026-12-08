# MAXADZ

Python CLI untuk pengujian akun MaxAdz dan pencatatan metadata akun QA lokal.

## Fitur dan menu

Menu utama:
- Login akun tersimpan
- Register akun baru
- Lihat daftar akun
- Generate image
- TempMail-MCP (konfigurasi dan registrasi QA satu akun)
- Keluar

Saat login, pilih satu akun dari daftar SQLite, masukkan password secara manual, lalu aplikasi login. Password dan kode OTP dimasukkan dengan tampilan karakter `*` agar isi aslinya tidak terlihat. Password tidak disimpan.

Setelah login, aplikasi menampilkan email dan credit, menawarkan klaim harian dengan konfirmasi `y/n`, lalu mengambil dan menampilkan credit terbaru.

Setelah login atau registrasi, refresh token disimpan melalui OS credential manager menggunakan paket `keyring` (Windows Credential Manager pada Windows). Token tidak disimpan sebagai teks biasa di SQLite. Pada menu Generate Image, pilih akun tersimpan; aplikasi mencoba memulihkan sesi dengan refresh token terlebih dahulu dan hanya meminta password jika sesi tidak dapat diperbarui. Jika server merotasi refresh token, token baru disimpan kembali.

## Integrasi TempMail-MCP (pengujian satu akun)

MAXADZ dapat menggunakan instance [Tempmail-MCP](https://github.com/sugionoofficial/Tempmail-MCP) melalui REST API lokal atau URL server milik Anda.

1. Jalankan Tempmail-MCP secara terpisah dan pastikan `/api/health` dapat diakses.
2. Pada file `.env` di folder Tempmail-MCP, atur `GMAIL_EMAIL` dan `GMAIL_APP_PASSWORD`. App Password adalah kredensial Gmail khusus aplikasi, bukan password login Gmail. Jangan masukkan kredensial ini ke MAXADZ atau commit ke Git.
3. Jalankan server Tempmail-MCP. Untuk konfigurasi lokal default, API tersedia di `http://127.0.0.1:8000`.
4. Pada file `.env` MAXADZ, atur:
   ```dotenv
   TEMPMAIL_API_URL=http://127.0.0.1:8000
   TEMPMAIL_PROVIDER=gmail
   TEMPMAIL_TAG_LENGTH=10
   TEMPMAIL_OTP_TIMEOUT=180
   ```
   Jika MAXADZ dan Tempmail-MCP berjalan pada perangkat/mesin berbeda, ganti URL dengan alamat server Tempmail-MCP yang dapat dijangkau MAXADZ.
5. Jalankan `python main.py`, pilih menu `[5] TempMail-MCP`, lalu pilih konfigurasi atau registrasi satu akun pengujian. Menu konfigurasi dapat menyimpan URL API, provider, panjang Mail Tag acak (4-20), dan batas tunggu OTP ke file `.env` MAXADZ.

MAXADZ meminta satu alias Gmail Tag+ dari provider `gmail`, mengirim permintaan OTP ke MAXADZ, memeriksa inbox melalui REST API, dan mencoba mendeteksi kode verifikasi. Password serta invite code MAXADZ tetap dimasukkan manual. Sebelum request registrasi dikirim, pengguna wajib mengetik `REGISTER` sebagai konfirmasi. Setelah berhasil, sesi disimpan melalui OS credential manager dan saldo ditampilkan.

Menu ini hanya menjalankan satu registrasi pengujian per pemanggilan. Tidak ada loop pembuatan akun, rotasi akun, atau klaim reward otomatis. Klaim harian tetap memerlukan konfirmasi `y/n` terpisah.

## Generate image

Pilih menu `Generate image`, pilih akun dari daftar akun tersimpan, lalu konfirmasi pengiriman. Sesi dipulihkan otomatis menggunakan refresh token yang tersimpan di OS credential manager. Jika token sudah kedaluwarsa atau dicabut oleh server, aplikasi meminta login ulang.

Parameter default mengikuti contoh request:
- `mode=1`
- `modelId=36`
- `ratio=9:16`
- `quality=1K`
- `templateId=2126235932727922689`

Setelah submit, CLI memeriksa `GET /api/creation/{recordId}?lang=id` setiap 5 detik. Status diperbarui pada baris terminal yang sama. Saat `resultUrl` tersedia, URL hasil ditampilkan. Tekan `Ctrl+C` untuk menghentikan pemantauan; tugas yang sudah diterima server mungkin tetap berjalan.

## Persyaratan

- Python 3.10 atau lebih baru.
- Koneksi internet.
- Git untuk mengambil atau memperbarui source code.
- Terminal PowerShell di Windows atau Termux di Android.

## Panduan Windows PowerShell

### A. Pertama kali menjalankan MAXADZ

1. Buka **PowerShell**.
2. Pastikan Git dan Python tersedia:
   ```powershell
   git --version
   py --version
   ```
   Jika perintah `py` tidak ditemukan, coba `python --version`. Instal Git dan Python 3.10+ jika belum tersedia.
3. Clone repository:
   ```powershell
   git clone https://github.com/sugionoofficial/MAXADZ.git
   ```
4. Masuk ke folder project:
   ```powershell
   cd MAXADZ
   ```
5. Buat virtual environment:
   ```powershell
   py -m venv .venv
   ```
   Jika menggunakan perintah `python`, jalankan `python -m venv .venv`.
6. Aktifkan virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   Jika PowerShell menolak aktivasi karena kebijakan eksekusi, izinkan hanya untuk jendela PowerShell saat ini:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```
7. Perbarui pip dan pasang seluruh dependensi:
   ```powershell
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```
   Pastikan paket `keyring` ikut terpasang. Jika muncul `ModuleNotFoundError: No module named 'keyring'`, jalankan:
   ```powershell
   python -m pip install keyring
   ```
8. Buat file konfigurasi lokal:
   ```powershell
   Copy-Item .env.example .env
   ```
   Jika file `.env` sudah ada, jangan menimpanya. Isi konfigurasi hanya jika memang diperlukan oleh versi project yang digunakan.
9. Jalankan aplikasi:
   ```powershell
   python main.py
   ```
10. Ikuti menu di layar. Saat diminta password atau OTP, ketikan karakter akan ditampilkan sebagai `*`.

### B. Menjalankan kembali setelah instalasi pertama

Setiap kali ingin menggunakan MAXADZ:

1. Buka PowerShell.
2. Masuk ke folder project:
   ```powershell
   cd MAXADZ
   ```
   Jika folder berada di lokasi lain, sesuaikan path, misalnya `cd C:\Users\lenovo\MAXADZ`.
3. Aktifkan virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
4. Jalankan:
   ```powershell
   python main.py
   ```

### C. Memperbarui MAXADZ ke versi terbaru

Tutup aplikasi terlebih dahulu, lalu jalankan dari folder repository:

```powershell
cd MAXADZ
git pull origin main
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Jika folder saat ini sudah berada di `C:\Users\lenovo\MAXADZ`, tidak perlu menjalankan `cd MAXADZ` lagi.

## Panduan Android Termux

### A. Pertama kali menjalankan MAXADZ

1. Buka aplikasi **Termux**.
2. Perbarui daftar paket dan paket yang terpasang:
   ```bash
   pkg update && pkg upgrade -y
   ```
3. Pasang Python dan Git:
   ```bash
   pkg install python git -y
   ```
4. Periksa instalasi:
   ```bash
   python --version
   git --version
   ```
   Gunakan Python 3.10 atau lebih baru.
5. Clone repository:
   ```bash
   git clone https://github.com/sugionoofficial/MAXADZ.git
   ```
6. Masuk ke folder project:
   ```bash
   cd MAXADZ
   ```
7. Buat virtual environment:
   ```bash
   python -m venv .venv
   ```
8. Aktifkan virtual environment:
   ```bash
   source .venv/bin/activate
   ```
   Jika berhasil, biasanya prompt terminal menampilkan awalan `(.venv)`.
9. Perbarui pip dan pasang dependensi:
   ```bash
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```
   Jika instalasi `keyring` belum tersedia, coba:
   ```bash
   python -m pip install keyring
   ```
10. Buat file konfigurasi lokal:
    ```bash
    cp .env.example .env
    ```
    Jika `.env` sudah ada, jangan menimpanya. Isi konfigurasi hanya jika memang diperlukan.
11. Jalankan aplikasi:
    ```bash
    python main.py
    ```
12. Ikuti menu di layar. Saat diminta password atau OTP, karakter yang diketik akan ditampilkan sebagai `*`.

### B. Menjalankan kembali setelah instalasi pertama

Setiap kali membuka sesi Termux baru:

```bash
cd MAXADZ
source .venv/bin/activate
python main.py
```

Jika folder project berada di lokasi lain, masuk ke folder tersebut terlebih dahulu. Virtual environment perlu diaktifkan kembali pada setiap sesi Termux baru.

### C. Memperbarui MAXADZ ke versi terbaru

Tutup aplikasi, lalu jalankan:

```bash
cd MAXADZ
git pull origin main
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

### Catatan penyimpanan sesi di Termux

Paket `keyring` digunakan untuk menyimpan refresh token melalui credential manager sistem operasi. Windows menyediakan Windows Credential Manager. Pada Termux, backend credential manager yang kompatibel mungkin tidak tersedia secara bawaan. Jika penyimpanan token gagal, aplikasi tetap dapat digunakan, tetapi sesi mungkin tidak dapat dipulihkan otomatis dan aplikasi dapat meminta login ulang. Jangan menyimpan refresh token atau password secara manual dalam file teks.

## Database lokal

Database `maxadz_accounts.db` dibuat otomatis di folder project. Jika Anda sudah memakai database dari versi sebelumnya, tabel akun tetap kompatibel. Jangan menghapus file database jika ingin mempertahankan daftar akun dan riwayat metadata lokal.

## Endpoint

- `POST /api/auth/email/send-code?lang=id`
- `POST /api/auth/email/register?lang=id`
- `POST /api/auth/email/login?lang=id`
- `POST /api/marketing/activity/DAILY_LOGIN/claim?lang=id`
- `GET /api/points/balance?lang=id`
- `POST /api/auth/refresh?lang=id` (retry setelah HTTP 401)
- `POST /api/creation/submit?lang=id`
- `GET /api/creation/{recordId}?lang=id`

## Keamanan dan batas penggunaan

- SQLite menyimpan email, user ID, credit terakhir, dan status claim.
- Password diminta saat login dan tidak disimpan.
- Refresh token disimpan melalui `keyring` jika credential manager sistem tersedia; access token hanya berada di memori proses. Jangan bagikan token.
- Masa berlaku refresh token ditentukan server MAXADZ; aplikasi tidak dapat membuat token berlaku selamanya.
- Jalankan hanya untuk akun yang diotorisasi. Satu akun diproses per sesi; tidak ada loop claim lintas akun.
- Jangan melewati CAPTCHA, verifikasi, rate limit, atau kontrol anti-abuse.
- Jangan unggah file `.env`, database lokal, password, OTP, access token, atau refresh token ke repository publik.
