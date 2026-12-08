import sqlite3
from datetime import datetime, timezone
from typing import Any


class AccountDatabase:
    """Simpan metadata dan riwayat; tidak menyimpan password atau token."""

    def __init__(self, path: str):
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                email TEXT PRIMARY KEY,
                user_id TEXT,
                balance TEXT,
                claim_status TEXT,
                claim_reward TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.connection.commit()

    def upsert_account(
        self,
        email: str,
        user_id: str,
        balance: Any,
        claim_status: str,
        claim_reward: Any,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.connection.execute(
            """
            INSERT INTO accounts
                (email, user_id, balance, claim_status, claim_reward, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET
                user_id=excluded.user_id,
                balance=COALESCE(excluded.balance, accounts.balance),
                claim_status=excluded.claim_status,
                claim_reward=excluded.claim_reward,
                updated_at=excluded.updated_at
            """,
            (
                email,
                user_id,
                None if balance is None else str(balance),
                claim_status,
                None if claim_reward is None else str(claim_reward),
                now,
                now,
            ),
        )
        self.connection.commit()

    def list_accounts(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT email, user_id, balance, claim_status, claim_reward,
                   created_at, updated_at
            FROM accounts ORDER BY updated_at DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]

    def update_balance(self, email: str, balance: Any) -> None:
        """Perbarui saldo saja tanpa mengubah status klaim atau metadata akun."""
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.connection.execute(
            """
            UPDATE accounts
            SET balance = ?, updated_at = ?
            WHERE email = ?
            """,
            (str(balance), now, email),
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()
