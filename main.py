import logging
import os
import re
import sys
import threading
import time

from maxadz.client import MaxAdzClient
from maxadz.config import load_settings
from maxadz.database import AccountDatabase
from maxadz.token_store import TokenStore
from maxadz.tempmail_client import TempMailClient




class UI:
    RED = "\033[91m"
    WHITE = "\033[97m"
    GRAY = "\033[90m"
    RESET = "\033[0m"

    @classmethod
    def header(cls):
        print(cls.RED + r"""
███╗   ███╗ █████╗ ██╗  ██╗ █████╗ ██████╗ ███████╗
████╗ ████║██╔══██╗╚██╗██╔╝██╔══██╗██╔══██╗╚══███╔╝
██╔████╔██║███████║ ╚███╔╝ ███████║██║  ██║  ███╔╝
██║╚██╔╝██║██╔══██║ ██╔██╗ ██╔══██║██║  ██║ ███╔╝
██║ ╚═╝ ██║██║  ██║██╔╝ ██╗██║  ██║██████╔╝███████╗
╚═╝     ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝ ╚══════╝
""" + cls.RESET)
        print(cls.GRAY + "IMAGE GENERATION PLATFORM | PREMIUM CONSOLE" + cls.RESET)
        print(cls.RED + "═" * 62 + cls.RESET)

    @classmethod
    def menu(cls, account_count: int):
        print(cls.WHITE + "MAIN MENU" + cls.RESET)
        print(f"[01] Login akun                 LOGIN")
        print(f"[02] Register akun baru         REGISTER")
        print(f"[03] Lihat daftar akun          ACCOUNTS")
        print(f"[04] Generate image             GENERATE")
        print(f"[05] TempMail-MCP               MAIL SERVICE")
        print("[Q ] Keluar dari MAXADZ")
        print(cls.GRAY + f"APP : READY | ACCOUNTS : {account_count}" + cls.RESET)


def sync_dashboard_balances(
    settings, db: AccountDatabase, token_store: TokenStore
) -> tuple[int, int]:
    """Sinkronkan saldo semua akun yang memiliki refresh token tersimpan."""
    accounts = db.list_accounts()
    updated = 0
    skipped = 0

    if not accounts:
        return updated, skipped

    with MaxAdzClient(settings) as client:
        for account in accounts:
            email = account.get("email")
            if not email:
                skipped += 1
                continue

            refresh = token_store.load(email)
            if not refresh:
                skipped += 1
                continue

            try:
                client.set_tokens("", refresh)
                if not client.refresh_session():
                    skipped += 1
                    continue

                result = client.get_balance()
                if not is_success(result):
                    skipped += 1
                    continue

                data = result.get("data") or {}
                balance = data.get("balance")
                if balance is None:
                    skipped += 1
                    continue

                db.update_balance(email, balance)
                if client.refresh_token:
                    token_store.save(email, client.refresh_token)
                updated += 1
            except Exception as exc:
                logging.warning(
                    "Sinkronisasi credit %s gagal (%s).",
                    email,
                    type(exc).__name__,
                )
                skipped += 1

    return updated, skipped


def _background_dashboard_sync(settings, database_path: str, state: dict) -> None:
    """Jalankan sinkronisasi di thread terpisah dengan koneksi SQLite sendiri."""
    db = AccountDatabase(database_path)
    try:
        updated, skipped = sync_dashboard_balances(settings, db, TokenStore())
        state["result"] = (updated, skipped)
    except Exception as exc:
        logging.warning("Sinkronisasi dashboard gagal (%s).", type(exc).__name__)
        state["result"] = (0, len(db.list_accounts()))
    finally:
        db.close()


def print_dashboard_stats(db: AccountDatabase) -> None:
    accounts = db.list_accounts()
    total_credit = 0.0
    accounts_with_balance = 0

    for account in accounts:
        raw_balance = account.get("balance")
        if raw_balance is None or str(raw_balance).strip() == "":
            continue
        try:
            value = float(str(raw_balance).replace(",", "").strip())
        except (TypeError, ValueError):
            continue
        total_credit += value
        accounts_with_balance += 1

    print("\n" + UI.RED + "SYSTEM OVERVIEW" + UI.RESET)
    print(f"TOTAL ACCOUNTS       : {len(accounts)}")
    print(f"TOTAL CREDIT         : {total_credit:,.2f}")
    print(f"ACCOUNTS WITH BALANCE: {accounts_with_balance}")
    print("\nRECENT ACCOUNTS")
    if not accounts:
        print("Belum ada akun tersimpan.")
    else:
        for account in accounts[:5]:
            balance = account.get("balance")
            balance_text = f"{balance}" if balance not in (None, "") else "Belum tersedia"
            print(f"- {account.get('email', '-')}: {balance_text}")


def masked_input(prompt: str) -> str:
    """Baca input tersembunyi dan tampilkan satu * untuk setiap karakter."""
    print(prompt, end="", flush=True)

    if sys.platform == "win32":
        import msvcrt

        chars = []
        while True:
            char = msvcrt.getwch()
            if char in ("\r", "\n"):
                print()
                return "".join(chars)
            if char == "\x03":
                raise KeyboardInterrupt
            if char == "\x08":
                if chars:
                    chars.pop()
                    sys.stdout.write("\b \b")
                    sys.stdout.flush()
                continue
            # Abaikan tombol khusus seperti panah dan function keys.
            if char in ("\x00", "\xe0"):
                msvcrt.getwch()
                continue
            if char.isprintable():
                chars.append(char)
                sys.stdout.write("*")
                sys.stdout.flush()

    import termios
    import tty

    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    chars = []
    try:
        tty.setraw(fd)
        while True:
            char = sys.stdin.read(1)
            if char in ("\r", "\n"):
                sys.stdout.write("\r\n")
                sys.stdout.flush()
                return "".join(chars)
            if char == "\x03":
                raise KeyboardInterrupt
            if char in ("\x7f", "\x08"):
                if chars:
                    chars.pop()
                    sys.stdout.write("\b \b")
                    sys.stdout.flush()
                continue
            if char.isprintable():
                chars.append(char)
                sys.stdout.write("*")
                sys.stdout.flush()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


def safe_email(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        raise ValueError("Format email tidak valid.")
    return value


def is_success(body: dict) -> bool:
    return body.get("success") is True and body.get("code") == 0


def print_result(label: str, body: dict) -> bool:
    success = is_success(body)
    message = body.get("msg") or body.get("desc") or "Tidak ada pesan"
    print(f"{label}: {'BERHASIL' if success else 'GAGAL'}")
    print(f"Pesan server: {message}")
    if not success:
        print(f"Kode respons: {body.get('code', 'tidak tersedia')}")
    return success


def select_saved_account(db: AccountDatabase) -> dict | None:
    rows = db.list_accounts()
    print("\n=== AKUN TERSIMPAN ===")
    if not rows:
        print("Belum ada akun tersimpan. Pilih Register untuk menambahkan akun.")
        return None
    for index, row in enumerate(rows, start=1):
        balance = row["balance"] if row["balance"] is not None else "belum tersedia"
        print(f"[{index}] {row['email']} | Credit tersimpan: {balance}")
    while True:
        choice = input("Pilih nomor akun (0 untuk batal): ").strip()
        if choice == "0":
            return None
        if choice.isdigit() and 1 <= int(choice) <= len(rows):
            return rows[int(choice) - 1]
        print("Pilihan tidak valid.")


def refresh_saved_account_balance(
    client: MaxAdzClient, db: AccountDatabase, token_store: TokenStore
) -> None:
    saved = select_saved_account(db)
    if not saved:
        return

    email = saved["email"]
    refresh = token_store.load(email)
    authenticated = False

    if refresh:
        client.set_tokens("", refresh)
        try:
            authenticated = client.refresh_session()
        except Exception as exc:
            print(f"Pemulihan sesi gagal ({type(exc).__name__}).")
        if not authenticated:
            token_store.delete(email)

    if not authenticated:
        print("Sesi tidak tersedia atau kedaluwarsa. Login diperlukan untuk akun ini.")
        password = masked_input("Password akun: ")
        login_result = client.login(email, password)
        if not print_result("Login", login_result):
            return
        data = login_result.get("data") or {}
        access = data.get("accessToken")
        refresh = data.get("refreshToken") or ""
        if not access:
            print("Access token tidak ditemukan; saldo tidak diperbarui.")
            return
        client.set_tokens(access, refresh)
        if refresh and not token_store.save(email, refresh):
            print("Peringatan: refresh token gagal disimpan di credential manager.")

    try:
        result = client.get_balance()
        if not is_success(result):
            print(f"Gagal mengambil saldo: {result.get('msg') or result.get('desc') or 'Respons server tidak berhasil'}.")
            return
        data = result.get("data") or {}
        balance = data.get("balance")
        if balance is None:
            print("Server tidak menyertakan nilai balance.")
            return
        db.update_balance(email, balance)
        if client.refresh_token:
            token_store.save(email, client.refresh_token)
        print(f"Credit terbaru {email}: {balance}")
        print("Saldo berhasil diperbarui di database lokal.")
    except Exception as exc:
        print(f"Gagal memperbarui saldo ({type(exc).__name__}): {exc}")


def show_balance(client: MaxAdzClient, email: str) -> str | None:
    print("\n=== INFORMASI AKUN ===")
    print(f"Email: {email}")
    try:
        result = client.get_balance()
        if not is_success(result):
            print("Credit: gagal dibaca dari server.")
            print(f"Pesan: {result.get('msg') or result.get('desc') or 'Tidak diketahui'}")
            return None
        data = result.get("data") or {}
        balance = data.get("balance")
        print(f"Credit: {balance if balance is not None else 'tidak tersedia'}")
        return None if balance is None else str(balance)
    except Exception as exc:
        print(f"Credit: gagal dibaca ({type(exc).__name__}).")
        return None


def claim_and_refresh_balance(
    client: MaxAdzClient,
    db: AccountDatabase,
    token_store: TokenStore,
    email: str,
    user_id: str,
    auto_mode: bool = False,
) -> None:
    current_balance = show_balance(client, email)

    claim_status = "SKIPPED"
    reward = None

    if auto_mode:
        print("\nMode otomatis: mengklaim bonus harian...")
        answer = "y"
    else:
        answer = input("Claim daily bonus? (y/n): ").strip().lower()

    if answer == "y":
        try:
            claim_result = client.claim_daily()

            if print_result("Claim harian", claim_result):
                claim_status = "SUCCESS"
                reward = (claim_result.get("data") or {}).get(
                    "rewardAmount"
                )
            else:
                claim_status = "FAILED"

        except Exception as exc:
            claim_status = "FAILED"
            print(f"Claim harian: GAGAL ({type(exc).__name__})")

    elif answer == "n":
        print("Claim harian dilewati.")
    else:
        print("Input tidak valid; claim harian dilewati.")

    print("\n=== CREDIT TERBARU SETELAH CLAIM ===")
    updated_balance = show_balance(client, email)

    db.upsert_account(
        email,
        user_id,
        updated_balance if updated_balance is not None else current_balance,
        claim_status,
        reward
    )

    if client.refresh_token and not token_store.save(
        email, client.refresh_token
    ):
        print("Peringatan: refresh token terbaru gagal disimpan di credential manager.")

    print("Data akun diperbarui di SQLite.")


def register_flow(
    client: MaxAdzClient, db: AccountDatabase, token_store: TokenStore
) -> None:
    email = safe_email(input("Email: "))
    send_result = client.send_code(email)
    if not print_result("Kirim kode", send_result):
        return

    print("Periksa inbox email tersebut.")
    otp = masked_input("Kode verifikasi: ").strip()
    if not re.fullmatch(r"\d{4,8}", otp):
        raise ValueError("Format kode verifikasi tidak valid.")

    password = masked_input("Password akun: ")
    if len(password) < 8:
        raise ValueError("Password minimal 8 karakter.")
    invite_code = input("Invite code (manual): ").strip()
    if not invite_code:
        raise ValueError("Invite code wajib diisi.")

    confirm = input(f"Konfirmasi registrasi untuk {email}? Ketik REGISTER: ")
    if confirm != "REGISTER":
        print("Dibatalkan. Tidak ada request registrasi dikirim.")
        return

    result = client.register(email, password, otp, invite_code)
    if not print_result("Registrasi", result):
        return

    data = result.get("data") or {}
    access = data.get("accessToken")
    refresh = data.get("refreshToken") or ""
    user_id = str(data.get("userId") or "")
    if not access:
        print("Registrasi sukses, tetapi token tidak ditemukan; sesi tidak dapat dilanjutkan.")
        db.upsert_account(email, user_id, None, "NOT_ATTEMPTED", None)
        return

    client.set_tokens(access, refresh)
    if refresh and not token_store.save(email, refresh):
        print("Peringatan: refresh token tidak dapat disimpan di penyimpanan aman perangkat.")
    db.upsert_account(email, user_id, None, "PENDING", None)
    claim_and_refresh_balance(client, db, token_store, email, user_id)


def login_flow(
    client: MaxAdzClient, db: AccountDatabase, token_store: TokenStore
) -> None:
    print("\n=== LOGIN AKUN MAXADZ ===")
    email = safe_email(input("Email MaxAdz: "))
    saved = next(
        (row for row in db.list_accounts() if row["email"].lower() == email.lower()),
        None,
    )
    if saved:
        print(f"Credit terakhir tersimpan: {saved['balance'] or 'belum tersedia'}")
    password = masked_input("Password akun: ")

    result = client.login(email, password)
    if not print_result("Login", result):
        return

    data = result.get("data") or {}
    access = data.get("accessToken")
    refresh = data.get("refreshToken") or ""
    user_id = str(data.get("userId") or (saved or {}).get("user_id") or "")
    if not access:
        print("Login sukses, tetapi access token tidak ditemukan.")
        return

    client.set_tokens(access, refresh)
    if refresh and not token_store.save(email, refresh):
        print("Peringatan: refresh token tidak dapat disimpan di penyimpanan aman perangkat.")
    print(f"Login berhasil: {email}")
    claim_and_refresh_balance(client, db, token_store, email, user_id)



def update_local_env(values: dict[str, str]) -> None:
    """Perbarui hanya key integrasi TempMail di .env tanpa menimpa konfigurasi lain."""
    path = ".env"
    try:
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except FileNotFoundError:
        lines = []

    updated = set()
    output = []
    for line in lines:
        stripped = line.strip()
        key = stripped.split("=", 1)[0] if "=" in stripped else ""
        if key in values:
            output.append(f"{key}={values[key]}")
            updated.add(key)
        else:
            output.append(line)
    for key, value in values.items():
        if key not in updated:
            output.append(f"{key}={value}")
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(output).rstrip() + "\n")


def configure_tempmail() -> None:
    print("\n=== KONFIGURASI TEMPMAIL-MCP ===")
    current_url = os.getenv("TEMPMAIL_API_URL", "http://127.0.0.1:8000")
    current_provider = os.getenv("TEMPMAIL_PROVIDER", "gmail")
    current_length = os.getenv("TEMPMAIL_TAG_LENGTH", "10")
    current_timeout = os.getenv("TEMPMAIL_OTP_TIMEOUT", "180")

    url = input(f"URL API [{current_url}]: ").strip() or current_url
    if not url.startswith(("http://", "https://")):
        raise ValueError("URL API harus diawali http:// atau https://.")
    provider = input(f"Provider [{current_provider}]: ").strip() or current_provider
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", provider):
        raise ValueError("Nama provider tidak valid.")
    length_text = input(f"Panjang Mail Tag 4-20 [{current_length}]: ").strip() or current_length
    tag_length = int(length_text)
    if not 4 <= tag_length <= 20:
        raise ValueError("Panjang Mail Tag harus 4 sampai 20 karakter.")
    timeout_text = input(f"Batas tunggu OTP dalam detik [{current_timeout}]: ").strip() or current_timeout
    timeout = int(timeout_text)
    if not 30 <= timeout <= 600:
        raise ValueError("Batas tunggu OTP harus 30 sampai 600 detik.")

    update_local_env({
        "TEMPMAIL_API_URL": url,
        "TEMPMAIL_PROVIDER": provider,
        "TEMPMAIL_TAG_LENGTH": str(tag_length),
        "TEMPMAIL_OTP_TIMEOUT": str(timeout),
    })
    print("Konfigurasi MAXADZ disimpan ke .env.")
    print("App Password Gmail tidak disimpan di MAXADZ.")
    print("Atur GMAIL_EMAIL dan GMAIL_APP_PASSWORD pada file .env milik server Tempmail-MCP, lalu restart server.")


def tempmail_menu_flow(
    client: MaxAdzClient, db: AccountDatabase, token_store: TokenStore
) -> None:
    print("\n=== TEMPMAIL-MCP ===")
    print("[1] Konfigurasi koneksi, provider, dan Mail Tag")
    print("[2] Registrasi satu akun pengujian")
    print("[0] Kembali")
    choice = input("Pilih menu: ").strip()
    if choice == "1":
        configure_tempmail()
    elif choice == "2":
        tempmail_register_flow(client, db, token_store)
    elif choice != "0":
        print("Pilihan tidak valid.")


def tempmail_register_flow(
    client: MaxAdzClient, db: AccountDatabase, token_store: TokenStore
) -> None:
    """Registrasi QA satu akun menggunakan satu mailbox TempMail-MCP."""
    api_url = os.getenv("TEMPMAIL_API_URL", "http://127.0.0.1:8000").strip()
    provider = os.getenv("TEMPMAIL_PROVIDER", "gmail").strip() or "gmail"
    timeout = int(os.getenv("TEMPMAIL_OTP_TIMEOUT", "180"))
    tag_length = int(os.getenv("TEMPMAIL_TAG_LENGTH", "10"))

    password = os.getenv("MAXADZ_REGISTER_PASSWORD", "")
    invite_code = os.getenv("MAXADZ_INVITE_CODE", "").strip()

    if len(password) < 8:
        raise ValueError(
            "MAXADZ_REGISTER_PASSWORD belum diatur atau kurang dari 8 karakter di .env."
        )
    if not invite_code:
        raise ValueError("MAXADZ_INVITE_CODE belum diatur di .env.")
    print("\n=== AUTO REGISTER (PENGUJIAN SATU AKUN) ===")
    print(f"TempMail API: {api_url}")
    print(f"Provider: {provider}")
    print("App Password Gmail tetap disimpan di konfigurasi server Tempmail-MCP, bukan di MAXADZ.")

    with TempMailClient(api_url, provider=provider) as mail:
        health = mail.health()
        provider_health = (health.get("providers") or {}).get(provider)
        if provider_health:
            if provider_health.get("status") != "ok":
                raise RuntimeError(
                    f"Provider {provider} belum sehat: {provider_health.get('status')}."
                )
        elif not health.get("healthy"):
            raise RuntimeError("Tempmail-MCP belum sehat. Periksa /api/health dan konfigurasi provider.")

        mailbox = mail.create_alias(tag_length=tag_length)
        email = safe_email(mailbox["email"])
        mail_token = mailbox["token"]
        mail_provider = mailbox["provider"]
        print(f"Alias email dibuat: {email}")
        print(f"Provider mailbox: {mail_provider}")

        send_result = client.send_code(email)
        if not print_result("Kirim OTP MAXADZ", send_result):
            print("Registrasi dihentikan karena permintaan OTP tidak berhasil.")
            return

        print(f"Menunggu email verifikasi (maksimal {timeout} detik).")
        started = time.monotonic()
        seen_ids: set[str] = set()
        otp = None
        spinner_frames = ("|", "/", "-", "\\")
        spinner_index = 0
        try:
            while time.monotonic() - started < timeout and not otp:
                messages = mail.list_messages(email, mail_token, mail_provider)
                for item in reversed(messages[-10:]):
                    message_id = str(item.get("id") or "")
                    if not message_id or message_id in seen_ids:
                        continue
                    seen_ids.add(message_id)
                    message = mail.read_message(email, message_id, mail_token, mail_provider)
                    otp = mail.extract_otp(message)
                    if otp:
                        break

                if otp:
                    sys.stdout.write("\r\033[2K")
                    sys.stdout.flush()
                    print(f"OTP terdeteksi: {otp}")
                    break

                elapsed = int(time.monotonic() - started)
                frame = spinner_frames[spinner_index % len(spinner_frames)]
                spinner_index += 1
                sys.stdout.write(
                    f"\r\033[2K\033[1;92m{frame} Menunggu OTP | Runtime {elapsed:02d}s\033[0m"
                )
                sys.stdout.flush()
                time.sleep(5)
        except KeyboardInterrupt:
            sys.stdout.write("\r\033[2K")
            sys.stdout.flush()
            print("Pemantauan OTP dibatalkan.")
            return

        if not otp:
            sys.stdout.write("\r\033[2K")
            sys.stdout.flush()
            print("OTP belum terdeteksi otomatis.")
            otp = masked_input("Masukkan OTP secara manual: ").strip()

        if not re.fullmatch(r"\d{4,8}", otp):
            raise ValueError("Format OTP tidak valid.")

        input("Tekan Enter untuk mengirim registrasi satu akun... ")

        result = client.register(email, password, otp, invite_code)
        if not print_result("Registrasi MAXADZ", result):
            return

        data = result.get("data") or {}
        access = data.get("accessToken")
        refresh = data.get("refreshToken") or ""
        user_id = str(data.get("userId") or "")
        if not access:
            print("Registrasi berhasil, tetapi access token tidak tersedia.")
            db.upsert_account(email, user_id, None, "NOT_ATTEMPTED", None)
            return

        client.set_tokens(access, refresh)
        if refresh and not token_store.save(email, refresh):
            print("Peringatan: refresh token gagal disimpan ke credential manager.")
        db.upsert_account(email, user_id, None, "PENDING", None)
        print("Akun pengujian tersimpan.")
        claim_and_refresh_balance(
            client, db, token_store, email, user_id, auto_mode=True
        )

        print("\nRegistrasi berhasil. Melanjutkan generate dengan akun yang sama...")
        generate_image_flow(
            client,
            db,
            token_store,
            account_email=email,
            use_current_session=True,
            auto_submit=True,
        )





def read_multiline_prompt() -> str:
    print("Masukkan prompt. Akhiri dengan satu baris .END")
    lines = []
    while True:
        line = input()
        if line.strip() == ".END":
            break
        lines.append(line)
    prompt = "\n".join(lines).strip()
    if not prompt:
        raise ValueError("Prompt tidak boleh kosong.")
    return prompt


def generate_image_flow(
    client: MaxAdzClient,
    db: AccountDatabase,
    token_store: TokenStore,
    account_email: str | None = None,
    use_current_session: bool = False,
    auto_submit: bool = False,
) -> None:
    if account_email:
        email = account_email
    else:
        saved = select_saved_account(db)
        if not saved:
            return
        email = saved["email"]

    refresh = "" if use_current_session else token_store.load(email)
    authenticated = use_current_session

    if refresh:
        client.set_tokens("", refresh)
        try:
            authenticated = client.refresh_session()
        except Exception:
            authenticated = False
        if authenticated:
            print(f"Sesi akun tersimpan berhasil dipulihkan: {email}")
            if client.refresh_token and client.refresh_token != refresh:
                token_store.save(email, client.refresh_token)
        else:
            print("Sesi tersimpan tidak dapat diperbarui; login ulang diperlukan.")
            token_store.delete(email)

    if not authenticated:
        password = masked_input("Password akun: ")
        login_result = client.login(email, password)
        if not print_result("Login", login_result):
            return
        data = login_result.get("data") or {}
        access = data.get("accessToken")
        refresh = data.get("refreshToken") or ""
        if not access:
            print("Login berhasil, tetapi access token tidak ditemukan.")
            return
        client.set_tokens(access, refresh)
        if refresh and not token_store.save(email, refresh):
            print("Peringatan: refresh token tidak dapat disimpan di penyimpanan aman perangkat.")
        print(f"Login berhasil: {email}")

    payload = {
        "mode": 1,
        "modelId": "36",
        "ratio": "9:16",
        "quality": "1K",
        "resolution": None,
        "duration": None,
        "prompt": """Subjek dan Format @Gambar 1 menjadi referensi utama untuk identitas model. Buat satu gambar potret editorial vertikal 9:16 dengan resolusi tinggi. Tampilkan orang yang sama di seluruh komposisi, dengan wajah, warna kulit, dan ciri khas yang konsisten. Gunakan busana yang terlihat pada foto atau ikuti arahan busana dari pengguna. Jika referensi hanya memperlihatkan wajah, pilih busana yang selaras dengan karakter model dan nuansa pemotretan.

Visual dan Tata Letak Padukan pose street style yang santai dengan pencahayaan dan komposisi editorial fashion mewah. Gunakan satu foto utama berukuran besar, sedikit bergeser ke salah satu sisi, serta dua potongan yang lebih kecil. Pada foto utama, model berpose percaya diri dengan posisi tubuh sedikit menyamping. Satu potongan kecil memperlihatkan ekspresi wajah, sementara potongan lainnya menangkap gerak bahu atau langkah ringan. Pertahankan pakaian dan aksesori yang sama di semua potongan. Gunakan satu bingkai yang sedikit miring, garis pemisah tipis, dan ruang kosong yang lapang agar komposisi terasa seperti halaman katalog belanja modern.

Pencahayaan dan Warna Gunakan cahaya studio lembut seperti sinar dari jendela besar. Beri sentuhan hangat pada bayangan sambil menjaga warna kulit dan pakaian tetap akurat. Pilih warna latar dari palet busana dan gunakan satu aksen kecil untuk menghubungkan ketiga potongan. Jaga wajah tetap tajam, tekstur kulit alami, dan detail kain terlihat jelas.""",
        "refImages": [
            {
                "name": "Gambar 1",
                "url": "https://sg-cos.maxai.art/20261208/mFYOkCudO1ysejQsLKe0kNv4YaSUsJ4i5BNrzZYU_WhatsApp_Image_2026-12-04_at_17.00.10.jpeg",
            }
        ],
        "templateId": "2126235932727922689",
        "creatorTemplateId": None,
    }

    if auto_submit:
        print("Mode otomatis: mengirim permintaan generate image...")
    else:
        confirm = input("Kirim permintaan generate image? (y/n): ").strip().lower()
        if confirm != "y":
            print("Generate dibatalkan.")
            return

    submit = client.submit_image(payload)
    if client.refresh_token:
        token_store.save(email, client.refresh_token)
    if not print_result("Submit generate image", submit):
        return
    result_data = submit.get("data") or {}
    record_id = str(result_data.get("recordId") or "")
    task_id = str(result_data.get("taskId") or "")
    if not record_id.isdigit():
        print("Server tidak mengembalikan recordId yang valid.")
        return

    print(f"Record ID: {record_id}")
    if task_id:
        print(f"Task ID: {task_id}")
    print("Menunggu hasil generate. Tekan Ctrl+C untuk menghentikan pemantauan.")

    started = time.monotonic()
    attempt = 0
    spinner_frames = ("|", "/", "-", "\\")
    spinner_index = 0
    next_poll = 0.0
    status_text = "Menghubungi server"
    try:
        while True:
            now = time.monotonic()
            if now >= next_poll:
                attempt += 1
                try:
                    status_result = client.get_creation(record_id)
                    if client.refresh_token:
                        token_store.save(email, client.refresh_token)
                    if is_success(status_result):
                        result = status_result.get("data") or {}
                        result_url = result.get("resultUrl")
                        if result_url:
                            elapsed = int(time.monotonic() - started)
                            sys.stdout.write("\r\033[2K")
                            sys.stdout.flush()
                            print(f"Generate selesai dalam {elapsed} detik.")
                            print(f"Result URL: {result_url}")
                            return
                        error_msg = result.get("errorMsg")
                        if error_msg:
                            sys.stdout.write("\r\033[2K")
                            sys.stdout.flush()
                            print(f"Generate gagal: {error_msg}")
                            return
                        status_text = f"Status: {result.get('status', 'diproses')}"
                    else:
                        status_text = f"Server: {status_result.get('msg') or 'masih diproses'}"
                except Exception as exc:
                    status_text = f"Menunggu respons ({type(exc).__name__})"
                next_poll = time.monotonic() + 5.0

            elapsed = int(time.monotonic() - started)
            frame = spinner_frames[spinner_index % len(spinner_frames)]
            spinner_index += 1
            line = f"{frame} Generate image | Percobaan {attempt} | {status_text} | Runtime {elapsed:02d}s"
            sys.stdout.write("\r\033[2K\033[1;92m" + line + "\033[0m")
            sys.stdout.flush()
            time.sleep(0.1)
    except KeyboardInterrupt:
        sys.stdout.write("\r\033[2K")
        sys.stdout.flush()
        print("Pemantauan dihentikan. Tugas di server mungkin tetap berjalan.")

def main() -> int:
    settings = load_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    # HTTP request logs akan memecah baris animasi polling; tampilkan hanya warning/error.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    db = AccountDatabase("maxadz_accounts.db")
    token_store = TokenStore()

    sync_state = {"thread": None, "result": None}

    try:
        while True:
            sync_thread = sync_state["thread"]
            if sync_thread is not None and not sync_thread.is_alive():
                sync_thread.join()
                sync_state["thread"] = None

            print("\033[2J\033[H", end="", flush=True)
            UI.header()
            account_count = len(db.list_accounts())
            UI.menu(account_count)

            if sync_thread is not None and sync_thread.is_alive():
                sync_label = "CREDIT SYNC : SEDANG BERJALAN DI LATAR BELAKANG"
            elif sync_state["result"] is not None:
                synced_count, skipped_count = sync_state["result"]
                sync_label = (
                    f"CREDIT SYNC : {synced_count} diperbarui | "
                    f"{skipped_count} dilewati"
                )
            else:
                sync_label = "CREDIT SYNC : MENUNGGU PROSES LATAR BELAKANG"

            print(UI.GRAY + sync_label + UI.RESET)
            print_dashboard_stats(db)
            print()

            # Mulai sinkronisasi setelah dashboard tampil; jangan tahan input menu.
            if sync_state["thread"] is None:
                worker = threading.Thread(
                    target=_background_dashboard_sync,
                    args=(settings, "maxadz_accounts.db", sync_state),
                    name="maxadz-credit-sync",
                    daemon=True,
                )
                sync_state["thread"] = worker
                worker.start()

            choice = input("MAXADZ » ").strip().lower()
            # Terima format nomor sesuai tampilan menu, misalnya 04 maupun 4.
            choice = choice.lstrip("0") or "0"

            if choice == "q":
                print("\nMAXADZ ditutup.")
                return 0
            if choice not in ("1", "2", "3", "4", "5"):
                print("Pilihan tidak valid.")
                time.sleep(1)
                continue

            try:
                with MaxAdzClient(settings) as client:
                    if choice == "1":
                        login_flow(client, db, token_store)
                    elif choice == "2":
                        register_flow(client, db, token_store)
                    elif choice == "3":
                        refresh_saved_account_balance(client, db, token_store)
                    elif choice == "4":
                        generate_image_flow(client, db, token_store)
                    elif choice == "5":
                        tempmail_menu_flow(client, db, token_store)
            except KeyboardInterrupt:
                print("\nProses dibatalkan.")
            except Exception as exc:
                print(f"Error: {type(exc).__name__}: {exc}", file=sys.stderr)

            input("\nTekan Enter untuk kembali ke menu utama...")

    except KeyboardInterrupt:
        print("\nMAXADZ dihentikan.")
        return 130
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
