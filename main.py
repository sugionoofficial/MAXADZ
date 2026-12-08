import getpass
import logging
import re
import sys

from maxadz.client import MaxAdzClient
from maxadz.config import load_settings


def safe_email(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        raise ValueError("Format email tidak valid.")
    return value


def print_result(label: str, body: dict) -> bool:
    # Do not print response data: successful registration includes bearer tokens.
    success = body.get("success") is True and body.get("code") == 0
    message = body.get("msg") or body.get("desc") or "Tidak ada pesan"
    print(f"{label}: {'BERHASIL' if success else 'GAGAL'}")
    print(f"Pesan server: {message}")
    if not success:
        print(f"Kode respons: {body.get('code', 'tidak tersedia')}")
    return success


def main() -> int:
    settings = load_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    print("MAXADZ — registrasi QA satu akun per proses")
    print("OTP dimasukkan manual. Token respons tidak ditampilkan atau disimpan.")
    try:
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
            return 0 if print_result("Registrasi", register_result) else 1

    except KeyboardInterrupt:
        print("\nDibatalkan oleh pengguna.")
        return 130
    except Exception as exc:
        # Avoid printing request/response objects or credential values.
        print(f"Error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
