"""Encrypted SQLite Dual-Pool Account Store (MONITOR vs. BOOKER) with 429001 Quarantine.

Maps 1:1 to the future Laravel 13 `portal_accounts` PostgreSQL model (`P4`).
Passwords are encrypted at rest with Fernet symmetric encryption; plaintext passwords
are never stored in SQLite or returned by listing endpoints.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from cryptography.fernet import Fernet

VALID_ROLES = frozenset({"monitor", "booker"})
VALID_ACCOUNT_STATUSES = frozenset({"ACTIVE", "COOLDOWN_429001", "COOLDOWN_OTP_BLOCK", "DISABLED"})


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: datetime | None = None) -> str:
    return (dt or _utc_now()).isoformat()


class AccountPoolStore:
    """Thread-safe encrypted SQLite store managing per-route Monitor and Booker portal accounts."""

    def __init__(self, db_path: Path, *, vault_key: str | None = None) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._fernet = Fernet(self._load_or_create_key(vault_key))
        self._init_schema()

    def _load_or_create_key(self, explicit_key: str | None) -> bytes:
        env_key = (explicit_key or os.getenv("ALAMIA_LOCAL_VAULT_KEY") or "").strip()
        if env_key:
            return env_key.encode("utf-8")
        key_file = self.db_path.parent / ".vault.key"
        if key_file.exists():
            return key_file.read_text(encoding="utf-8").strip().encode("utf-8")
        generated = Fernet.generate_key()
        key_file.write_text(generated.decode("utf-8"), encoding="utf-8")
        return generated

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS portal_accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    label TEXT NOT NULL,
                    route_code TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'monitor',
                    username TEXT NOT NULL,
                    password_enc TEXT NOT NULL,
                    proxy_string TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    cooldown_until TEXT NOT NULL DEFAULT '',
                    last_used_at TEXT NOT NULL DEFAULT '',
                    last_login_at TEXT NOT NULL DEFAULT '',
                    login_count_24h INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_portal_accounts_user_route_role
                ON portal_accounts (username, route_code, role)
                """
            )
            conn.commit()

    def _encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def _decrypt(self, ciphertext: str) -> str:
        return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")

    def _auto_release_expired(self, conn: sqlite3.Connection) -> None:
        now_iso = _utc_iso()
        conn.execute(
            """
            UPDATE portal_accounts
            SET status = 'ACTIVE', cooldown_until = '', last_error = '', updated_at = ?
            WHERE status IN ('COOLDOWN_429001', 'COOLDOWN_OTP_BLOCK') AND cooldown_until != '' AND cooldown_until <= ?
            """,
            (now_iso, now_iso),
        )

    def _sanitize_row(self, row: sqlite3.Row, shared_usernames: set[str]) -> dict[str, Any]:
        d = dict(row)
        d.pop("password_enc", None)
        d["has_password"] = True
        d["shared_across_routes"] = d["username"].lower() in shared_usernames
        return d

    def list_accounts(self, *, route_code: str | None = None) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            self._auto_release_expired(conn)
            conn.commit()
            all_rows = conn.execute("SELECT username, route_code FROM portal_accounts").fetchall()
            routes_by_user: dict[str, set[str]] = {}
            for r in all_rows:
                routes_by_user.setdefault(r["username"].lower(), set()).add(r["route_code"])
            shared = {u for u, rset in routes_by_user.items() if len(rset) > 1}

            if route_code:
                rows = conn.execute(
                    "SELECT * FROM portal_accounts WHERE route_code = ? ORDER BY role ASC, id ASC",
                    (route_code,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM portal_accounts ORDER BY route_code ASC, role ASC, id ASC").fetchall()
        return [self._sanitize_row(r, shared) for r in rows]

    def create_account(
        self,
        *,
        label: str,
        route_code: str,
        role: str,
        username: str,
        password: str,
        proxy_string: str = "",
    ) -> dict[str, Any]:
        role_norm = role.strip().lower()
        if role_norm not in VALID_ROLES:
            raise ValueError(f"Invalid role '{role}'. Must be 'monitor' or 'booker'.")
        now = _utc_iso()
        enc = self._encrypt(password)
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO portal_accounts (
                    label, route_code, role, username, password_enc, proxy_string,
                    status, cooldown_until, last_used_at, last_login_at, login_count_24h,
                    last_error, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', '', '', '', 0, '', ?, ?)
                """,
                (label.strip(), route_code.strip(), role_norm, username.strip(), enc, proxy_string.strip(), now, now),
            )
            conn.commit()
            acct_id = cur.lastrowid
        return next(a for a in self.list_accounts() if a["id"] == acct_id)

    def update_account(self, account_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        for key in ("label", "route_code", "role", "username", "proxy_string", "status"):
            if key in fields and fields[key] is not None:
                val = str(fields[key]).strip()
                if key == "role" and val.lower() not in VALID_ROLES:
                    raise ValueError(f"Invalid role '{val}'.")
                if key == "status" and val not in VALID_ACCOUNT_STATUSES:
                    raise ValueError(f"Invalid status '{val}'.")
                updates.append(f"{key} = ?")
                params.append(val.lower() if key == "role" else val)
        if fields.get("password"):
            updates.append("password_enc = ?")
            params.append(self._encrypt(str(fields["password"])))
        if not updates:
            return next((a for a in self.list_accounts() if a["id"] == account_id), None)

        updates.append("updated_at = ?")
        params.append(_utc_iso())
        params.append(account_id)
        with self._lock, self._connect() as conn:
            cur = conn.execute(f"UPDATE portal_accounts SET {', '.join(updates)} WHERE id = ?", params)
            conn.commit()
            if cur.rowcount == 0:
                return None
        return next((a for a in self.list_accounts() if a["id"] == account_id), None)

    def delete_account(self, account_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM portal_accounts WHERE id = ?", (account_id,))
            conn.commit()
            return cur.rowcount == 1

    def pick_account(self, route_code: str, role: str = "monitor") -> dict[str, Any] | None:
        """Select least-recently-used ACTIVE account for (route_code, role) with decrypted password."""
        role_norm = role.strip().lower()
        with self._lock, self._connect() as conn:
            self._auto_release_expired(conn)
            row = conn.execute(
                """
                SELECT * FROM portal_accounts
                WHERE route_code = ? AND role = ? AND status = 'ACTIVE'
                ORDER BY last_used_at ASC, id ASC
                LIMIT 1
                """,
                (route_code, role_norm),
            ).fetchone()
            # If no dedicated booker is configured yet, fall back to a healthy monitor for the SAME route
            fallback_used = False
            if row is None and role_norm == "booker":
                row = conn.execute(
                    """
                    SELECT * FROM portal_accounts
                    WHERE route_code = ? AND role = 'monitor' AND status = 'ACTIVE'
                    ORDER BY last_used_at ASC, id ASC
                    LIMIT 1
                    """,
                    (route_code,),
                ).fetchone()
                fallback_used = row is not None

            if row is None:
                conn.commit()
                return None

            now = _utc_iso()
            conn.execute(
                "UPDATE portal_accounts SET last_used_at = ?, updated_at = ? WHERE id = ?",
                (now, now, row["id"]),
            )
            conn.commit()
            data = dict(row)
            data["password"] = self._decrypt(data.pop("password_enc"))
            data["fallback_from_monitor"] = fallback_used
            return data

    def record_login(self, account_id: int) -> None:
        now = _utc_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE portal_accounts
                SET last_login_at = ?, login_count_24h = login_count_24h + 1, updated_at = ?
                WHERE id = ?
                """,
                (now, now, account_id),
            )
            conn.commit()

    def quarantine_account(
        self,
        account_id: int,
        *,
        hours: float = 24,
        reason: str = "429001",
        status: str = "COOLDOWN_429001",
    ) -> dict[str, Any] | None:
        status_norm = status if status in VALID_ACCOUNT_STATUSES else "COOLDOWN_429001"
        now = _utc_now()
        until = _utc_iso(now + timedelta(hours=hours))
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE portal_accounts
                SET status = ?, cooldown_until = ?, last_error = ?, updated_at = ?
                WHERE id = ?
                """,
                (status_norm, until, reason, _utc_iso(now), account_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
        return next((a for a in self.list_accounts() if a["id"] == account_id), None)

    def release_account(self, account_id: int) -> dict[str, Any] | None:
        now = _utc_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE portal_accounts
                SET status = 'ACTIVE', cooldown_until = '', last_error = '', updated_at = ?
                WHERE id = ?
                """,
                (now, account_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
        return next((a for a in self.list_accounts() if a["id"] == account_id), None)

    def has_healthy_account(self, route_code: str, role: str = "monitor") -> bool:
        with self._lock, self._connect() as conn:
            self._auto_release_expired(conn)
            conn.commit()
            row = conn.execute(
                "SELECT 1 FROM portal_accounts WHERE route_code = ? AND status = 'ACTIVE' AND (role = ? OR ? = 'booker') LIMIT 1",
                (route_code, role, role),
            ).fetchone()
            return row is not None
