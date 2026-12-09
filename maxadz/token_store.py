import hashlib
import hmac
import json
import os
import secrets
import tempfile
import threading

from pathlib import Path

import keyring
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad


class TokenStore:
    """
    Penyimpanan refresh token lintas platform.

    Windows:
      - Credential Manager melalui keyring.
      - AES-256-CBC + HMAC-SHA256 melalui PyCryptodome.

    Termux/Linux:
      - Keyring jika backend tersedia.
      - AES-256-CBC + HMAC-SHA256 melalui PyCryptodome.

    Format vault MAXADZ01 dipertahankan agar kompatibel
    dengan implementasi sebelumnya.
    """

    SERVICE_NAME = "MAXADZ-CLI"
    MAGIC = b"MAXADZ01"

    def __init__(self, directory=None):
        self._lock = threading.RLock()

        self._directory = (
            Path(directory)
            if directory is not None
            else Path.home() / ".config" / "maxadz"
        )

        self._key_file = self._directory / "token.key"
        self._vault_file = self._directory / "tokens.enc"

        try:
            backend = keyring.get_keyring()
            self._use_keyring = (
                getattr(backend, "priority", 0) > 0
            )
        except Exception:
            self._use_keyring = False

    @staticmethod
    def _normalize_email(email):
        if not isinstance(email, str):
            return ""
        return email.strip().lower()

    def _ensure_directory(self):
        self._directory.mkdir(parents=True, exist_ok=True)

        try:
            os.chmod(self._directory, 0o700)
        except OSError:
            pass

    def _get_keys(self):
        self._ensure_directory()

        if not self._key_file.exists():
            if self._vault_file.exists():
                raise RuntimeError(
                    "Kunci token tidak ditemukan. "
                    "Vault lama dipertahankan dan tidak ditimpa."
                )

            keys = secrets.token_bytes(64)

            try:
                fd = os.open(
                    str(self._key_file),
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                    0o600,
                )
            except FileExistsError:
                keys = self._key_file.read_bytes()
            else:
                with os.fdopen(fd, "wb") as file:
                    file.write(keys)
                    file.flush()
                    os.fsync(file.fileno())
        else:
            keys = self._key_file.read_bytes()

        if len(keys) != 64:
            raise RuntimeError(
                "Ukuran kunci token tidak valid."
            )

        try:
            os.chmod(self._key_file, 0o600)
        except OSError:
            pass

        return keys[:32], keys[32:]

    def _aes_encrypt(self, key, iv, plaintext):
        cipher = AES.new(
            key,
            AES.MODE_CBC,
            iv,
        )

        padded = pad(
            plaintext,
            AES.block_size,
        )

        return cipher.encrypt(padded)

    def _aes_decrypt(self, key, iv, ciphertext):
        cipher = AES.new(
            key,
            AES.MODE_CBC,
            iv,
        )

        padded = cipher.decrypt(ciphertext)

        return unpad(
            padded,
            AES.block_size,
        )

    def _encrypt(self, plaintext):
        encryption_key, mac_key = self._get_keys()
        iv = secrets.token_bytes(16)

        ciphertext = self._aes_encrypt(
            encryption_key,
            iv,
            plaintext,
        )

        authenticated_data = self.MAGIC + iv + ciphertext

        signature = hmac.new(
            mac_key,
            authenticated_data,
            hashlib.sha256,
        ).digest()

        return authenticated_data + signature

    def _decrypt(self, encrypted):
        minimum_size = len(self.MAGIC) + 16 + 16 + 32

        if len(encrypted) < minimum_size:
            raise ValueError("Vault terlalu pendek.")

        if not encrypted.startswith(self.MAGIC):
            raise ValueError("Format vault tidak dikenal.")

        encryption_key, mac_key = self._get_keys()

        iv_start = len(self.MAGIC)
        ciphertext_start = iv_start + 16
        mac_start = len(encrypted) - 32

        iv = encrypted[iv_start:ciphertext_start]
        ciphertext = encrypted[ciphertext_start:mac_start]
        received_mac = encrypted[mac_start:]

        if not ciphertext or len(ciphertext) % 16 != 0:
            raise ValueError(
                "Panjang ciphertext tidak valid."
            )

        authenticated_data = encrypted[:mac_start]

        expected_mac = hmac.new(
            mac_key,
            authenticated_data,
            hashlib.sha256,
        ).digest()

        if not hmac.compare_digest(
            received_mac,
            expected_mac,
        ):
            raise ValueError(
                "Integritas vault gagal diverifikasi."
            )

        return self._aes_decrypt(
            encryption_key,
            iv,
            ciphertext,
        )

    def _read_vault(self):
        if not self._vault_file.exists():
            return {}

        encrypted = self._vault_file.read_bytes()
        plaintext = self._decrypt(encrypted)

        data = json.loads(
            plaintext.decode("utf-8")
        )

        if not isinstance(data, dict):
            raise ValueError(
                "Struktur vault tidak valid."
            )

        if not all(
            isinstance(email, str)
            and isinstance(token, str)
            for email, token in data.items()
        ):
            raise ValueError(
                "Data token dalam vault tidak valid."
            )

        return data

    def _write_vault(self, data):
        self._ensure_directory()

        plaintext = json.dumps(
            data,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")

        encrypted = self._encrypt(plaintext)

        fd, temp_path = tempfile.mkstemp(
            prefix="tokens-",
            suffix=".tmp",
            dir=str(self._directory),
        )

        try:
            try:
                os.fchmod(fd, 0o600)
            except (AttributeError, OSError):
                pass

            with os.fdopen(fd, "wb") as file:
                file.write(encrypted)
                file.flush()
                os.fsync(file.fileno())

            os.replace(
                temp_path,
                self._vault_file,
            )

            try:
                os.chmod(self._vault_file, 0o600)
            except OSError:
                pass

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def load(self, email):
        email = self._normalize_email(email)

        if not email:
            return None

        with self._lock:
            if self._use_keyring:
                try:
                    token = keyring.get_password(
                        self.SERVICE_NAME,
                        email,
                    )

                    if token:
                        return token

                except Exception:
                    pass

            try:
                return self._read_vault().get(email)
            except Exception:
                return None

    def save(self, email, refresh_token):
        email = self._normalize_email(email)

        if (
            not email
            or not isinstance(refresh_token, str)
            or not refresh_token
        ):
            return False

        with self._lock:
            if self._use_keyring:
                try:
                    keyring.set_password(
                        self.SERVICE_NAME,
                        email,
                        refresh_token,
                    )
                    return True
                except Exception:
                    pass

            try:
                data = self._read_vault()
                data[email] = refresh_token
                self._write_vault(data)
                return True
            except Exception:
                return False

    def delete(self, email):
        email = self._normalize_email(email)

        if not email:
            return

        with self._lock:
            if self._use_keyring:
                try:
                    keyring.delete_password(
                        self.SERVICE_NAME,
                        email,
                    )
                except Exception:
                    pass

            try:
                data = self._read_vault()

                if email in data:
                    del data[email]
                    self._write_vault(data)

            except Exception:
                pass
