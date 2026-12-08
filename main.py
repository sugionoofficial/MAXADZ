import getpass
import logging
import re
import sys

from maxadz.client import MaxAdzClient
from maxadz.config import load_settings
from maxadz.database import AccountDatabase


def safe_email(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        raise ValueError("Format email tidak valid.")
    return value


def is_success(body: dict) -> bool:
    return body.get("success") is True and body.get("code") == 0


def print_result(label: str, body: dict) -> bool:
    # Registration response contains bearer tokens; never print response data.
    success = is_success(body)
    message = body.get("msg") or body.get("desc") or "Tidak ada pesan"
    print(f"{label}: {'BERHASIL' if success else 'GAGAL'}")
    print(f"Pesan server: {message}")
    if not success:
        print(f"Kode respons: {body.get('code', 'tidak tersedia')}")
    return success


def show_account_history(db: AccountDatabase) -> None:
    rows = db.list_accounts()
    print("\n=== RIWAYAT AKUN (SQLite) ===")
    if not rows:
        print("Belum ada data akun.")
        return
    for row in rows:
        print(
            f"Email: {row['email']} | User ID: {row['user_id'] or '-'} | "
            f"Balance terakhir: {row['balance'] if row['balance'] is not None else '-'} | "
            f"Claim: {row['claim_status'] or '-'} | Update: {row['updated_at']}"
        )


def main() -> int:
    settings = load_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    db = AccountDatabase("maxadz_accounts.db")

    print("MAXADZ — registrasi QA satu akun per proses")
    print("OTP manual. Token hanya disimpan sementara di memori proses.")
    try:
        menu = input("[1] Registrasi akun QA  [2] Lihat riwayat SQLite  [q] Keluar: ").strip().lower()
        if menu == "2":
            show_account_history(db)
            return 0
        if menu != "1":
            return 0

        email = safe_email(input("Email: "))
        with MaxAdzClient(settings) as client:
            send_result = client.send_code(email)
            if not print_result("Kirim kode", send_result):
                return 1

            print("Periksa inbox email tersebut.")
            otp = getpass.getpass("Kode verifikasi (input tersembunyi): ").strip()
            if not re.fullmatch(r"\d{4,8}", otp):
                raise ValueError("Format kode verifikasi tidak valid.")

            password = getpass.getpass("Password akun (input tersembunyi): ")
            if len(password) < 8:
                raise ValueError("Password minimal 8 karakter.")

            invite_code = input("Invite code (manual): ").strip()
            if not invite_code:
                raise ValueError("Invite code wajib diisi.")

            confirm = input(f"Konfirmasi registrasi untuk {email}? Ketik REGISTER: ")
            if confirm != "REGISTER":
                print("Dibatalkan. Tidak ada request registrasi dikirim.")
                return 0

            register_result = client.register(email, password, otp, invite_code)
            if not print_result("Registrasi", register_result):
                return 1

            data = register_result.get("data") or {}
            access_token = data.get("accessToken")
            refresh_token = data.get("refreshToken")
            user_id = str(data.get("userId") or "")
            if not access_token:
                print("Registrasi sukses, tetapi access token tidak ditemukan; klaim dilewati.")
                db.upsert_account(email, user_id, None, "NOT_ATTEMPTED", None)
                return 0

            client.set_tokens(access_token, refresh_token or "")
            db.upsert_account(email, user_id, None, "PENDING", None)

            claim_status = "SKIPPED"
            claim_reward = None
            answer = input("Claim daily bonus? (y/n): ").strip().lower()
            if answer == "y":
                try:
                    claim_result = client.claim_daily()
                    if print_result("Claim harian", claim_result):
                        claim_status = "SUCCESS"
                        claim_data = claim_result.get("data") or {}
                        claim_reward = claim_data.get("rewardAmount")
                    else:
                        claim_status = "FAILED"
                except Exception as exc:
                    claim_status = "FAILED"
                    print(f"Claim harian: GAGAL ({type(exc).__name__})")
            elif answer == "n":
                print("Claim harian dilewati.")
            else:
                print("Input bukan y/n; claim harian dilewati.")

            balance_value = None
            try:
                balance_result = client.get_balance()
                if is_success(balance_result):
                    balance_data = balance_result.get("data") or {}
                    balance_value = balance_data.get("balance")
                    print("\n=== HASIL AKUN ===")
                    print(f"Email: {email}")
                    print(f"Balance: {balance_value if balance_value is not None else 'tidak tersedia'}")
                else:
                    print("\n=== HASIL AKUN ===")
                    print(f"Email: {email}")
                    print("Balance: gagal dibaca dari server.")
                    print(f"Pesan server: {balance_result.get('msg') or balance_result.get('desc')}")
            except Exception as exc:
                print("\n=== HASIL AKUN ===")
                print(f"Email: {email}")
                print(f"Balance: gagal dibaca ({type(exc).__name__}).")

            db.upsert_account(email, user_id, balance_value, claim_status, claim_reward)
            print("Riwayat akun disimpan ke maxadz_accounts.db.")
            return 0

    except KeyboardInterrupt:
        print("\nDibatalkan oleh pengguna.")
        return 130
    except Exception as exc:
        print(f"Error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
