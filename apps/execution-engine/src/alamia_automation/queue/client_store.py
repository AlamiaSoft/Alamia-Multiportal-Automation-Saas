"""Persistent SQLite client queue store for client-driven slot polling and booking."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

VALID_STATUSES = frozenset({
    "QUEUED",
    "BOOKING",
    "AWAITING_OTP",
    "AWAITING_PAYMENT",
    "BOOKED",
    "FAILED",
    "PAUSED",
})


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ClientQueueStore:
    """Thread-safe SQLite store persisting agency client booking requests across restarts."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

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
                CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    firstname TEXT NOT NULL,
                    surname TEXT NOT NULL,
                    dateofbirth TEXT NOT NULL,
                    gender TEXT NOT NULL DEFAULT 'M',
                    nationality TEXT NOT NULL DEFAULT 'PK',
                    passportnumber TEXT NOT NULL,
                    passport_expiry TEXT NOT NULL,
                    email TEXT NOT NULL,
                    phone_prefix TEXT NOT NULL DEFAULT '+92',
                    phone_number TEXT NOT NULL,
                    route_code TEXT NOT NULL DEFAULT '',
                    location_code TEXT NOT NULL DEFAULT '',
                    category_code TEXT NOT NULL DEFAULT '',
                    sub_category_code TEXT NOT NULL DEFAULT '',
                    date_from TEXT NOT NULL DEFAULT '',
                    date_to TEXT NOT NULL DEFAULT '',
                    priority INTEGER NOT NULL DEFAULT 100,
                    status TEXT NOT NULL DEFAULT 'QUEUED',
                    prewarmed_urn TEXT NOT NULL DEFAULT '',
                    reference_number TEXT NOT NULL DEFAULT '',
                    last_error TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            # Safe schema upgrades for existing local SQLite databases
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(clients)").fetchall()}
            if "prewarmed_urn" not in cols:
                conn.execute("ALTER TABLE clients ADD COLUMN prewarmed_urn TEXT NOT NULL DEFAULT ''")
            if "sub_category_code" not in cols:
                conn.execute("ALTER TABLE clients ADD COLUMN sub_category_code TEXT NOT NULL DEFAULT ''")
            if "lease_id" not in cols:
                conn.execute("ALTER TABLE clients ADD COLUMN lease_id TEXT NOT NULL DEFAULT ''")
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_clients_passport_route
                ON clients (passportnumber, route_code)
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS client_fallback_centers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id INTEGER NOT NULL,
                    location_code TEXT NOT NULL,
                    priority INTEGER NOT NULL DEFAULT 10,
                    allow_booking INTEGER NOT NULL DEFAULT 1,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    revoked_at TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_client_fallback_unique
                ON client_fallback_centers (client_id, location_code)
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS fallback_audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id INTEGER NOT NULL,
                    route_code TEXT NOT NULL,
                    location_code TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def import_records(self, records: list[dict[str, Any]]) -> dict[str, int]:
        """Upsert validated CSV/JSON client records while preserving BOOKED/AWAITING_PAYMENT rows."""
        inserted = 0
        updated = 0
        skipped_locked = 0
        now = _utc_now()

        with self._lock, self._connect() as conn:
            for rec in records:
                passport = str(rec["passportnumber"]).strip()
                route_code = str(rec.get("route_code", "")).strip()
                priority = int(rec.get("priority") or 100)

                existing = conn.execute(
                    "SELECT id, status FROM clients WHERE passportnumber = ? AND route_code = ?",
                    (passport, route_code),
                ).fetchone()

                if existing is None:
                    conn.execute(
                        """
                        INSERT INTO clients (
                            firstname, surname, dateofbirth, gender, nationality,
                            passportnumber, passport_expiry, email, phone_prefix, phone_number,
                            route_code, location_code, category_code, sub_category_code, date_from, date_to,
                            priority, status, reference_number, last_error, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'QUEUED', '', '', ?, ?)
                        """,
                        (
                            rec["firstname"],
                            rec["surname"],
                            rec["dateofbirth"],
                            rec.get("gender", "M"),
                            rec.get("nationality", "PK"),
                            passport,
                            rec["passport_expiry"],
                            rec["email"],
                            rec.get("phone_prefix", "+92"),
                            rec["phone_number"],
                            route_code,
                            rec.get("location_code", ""),
                            rec.get("category_code", ""),
                            rec.get("sub_category_code", ""),
                            rec.get("date_from", ""),
                            rec.get("date_to", ""),
                            priority,
                            now,
                            now,
                        ),
                    )
                    inserted += 1
                elif existing["status"] in ("BOOKED", "AWAITING_PAYMENT", "BOOKING", "AWAITING_OTP"):
                    skipped_locked += 1
                else:
                    conn.execute(
                        """
                        UPDATE clients SET
                            firstname = ?, surname = ?, dateofbirth = ?, gender = ?, nationality = ?,
                            passport_expiry = ?, email = ?, phone_prefix = ?, phone_number = ?,
                            location_code = ?, category_code = ?, sub_category_code = ?, date_from = ?, date_to = ?,
                            priority = ?, status = 'QUEUED', last_error = '', updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            rec["firstname"],
                            rec["surname"],
                            rec["dateofbirth"],
                            rec.get("gender", "M"),
                            rec.get("nationality", "PK"),
                            rec["passport_expiry"],
                            rec["email"],
                            rec.get("phone_prefix", "+92"),
                            rec["phone_number"],
                            rec.get("location_code", ""),
                            rec.get("category_code", ""),
                            rec.get("sub_category_code", ""),
                            rec.get("date_from", ""),
                            rec.get("date_to", ""),
                            priority,
                            now,
                            existing["id"],
                        ),
                    )
                    updated += 1
            conn.commit()

        return {"inserted": inserted, "updated": updated, "skipped_locked": skipped_locked}

    def list_clients(self, *, status: str | None = None, route_code: str | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if route_code:
            clauses.append("route_code = ?")
            params.append(route_code)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM clients {where} ORDER BY priority ASC, id ASC"
        with self._lock, self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def get_client(self, client_id: int) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        return dict(row) if row else None

    def update_status(
        self,
        client_id: int,
        status: str,
        *,
        reference_number: str | None = None,
        last_error: str | None = None,
    ) -> dict[str, Any] | None:
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid client status '{status}'.")
        now = _utc_now()
        with self._lock, self._connect() as conn:
            existing = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
            if not existing:
                return None
            ref = reference_number if reference_number is not None else existing["reference_number"]
            err = last_error if last_error is not None else existing["last_error"]
            conn.execute(
                "UPDATE clients SET status = ?, reference_number = ?, last_error = ?, updated_at = ? WHERE id = ?",
                (status, ref, err, now, client_id),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        return dict(row) if row else None

    def set_prewarmed_urn(self, client_id: int, urn: str) -> None:
        """Persist a pre-registered VFS URN so slot-drop booking skips /applicants and /fees."""
        now = _utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE clients SET prewarmed_urn = ?, updated_at = ? WHERE id = ?",
                (urn.strip(), now, client_id),
            )
            conn.commit()

    def lock_client_for_booking(self, client_id: int) -> bool:
        """Atomically transition a QUEUED client to BOOKING to prevent duplicate bookings."""
        now = _utc_now()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "UPDATE clients SET status = 'BOOKING', last_error = '', updated_at = ? WHERE id = ? AND status = 'QUEUED'",
                (now, client_id),
            )
            conn.commit()
            return cur.rowcount == 1

    def create_client(self, rec: dict[str, Any]) -> dict[str, Any]:
        """Insert or upsert a single client from the Operator Console UI and return the saved row."""
        self.import_records([rec])
        passport = str(rec["passportnumber"]).strip()
        route_code = str(rec.get("route_code", "")).strip()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM clients WHERE passportnumber = ? AND route_code = ?",
                (passport, route_code),
            ).fetchone()
        if not row:
            raise RuntimeError("Failed to persist client record.")
        return dict(row)

    def update_client(self, client_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        """Update editable fields for an existing persisted client record."""
        allowed = (
            "firstname", "surname", "dateofbirth", "gender", "nationality",
            "passportnumber", "passport_expiry", "email", "phone_prefix", "phone_number",
            "route_code", "location_code", "category_code", "sub_category_code", "date_from", "date_to", "priority",
        )
        updates: list[str] = []
        params: list[Any] = []
        for key in allowed:
            if key in fields and fields[key] is not None:
                val = int(fields[key]) if key == "priority" else str(fields[key]).strip()
                updates.append(f"{key} = ?")
                params.append(val)
        if not updates:
            return self.get_client(client_id)

        updates.append("updated_at = ?")
        params.append(_utc_now())
        params.append(client_id)

        with self._lock, self._connect() as conn:
            cur = conn.execute(f"UPDATE clients SET {', '.join(updates)} WHERE id = ?", params)
            conn.commit()
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        return dict(row) if row else None

    def delete_client(self, client_id: int) -> bool:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM client_fallback_centers WHERE client_id = ?", (client_id,))
            cur = conn.execute("DELETE FROM clients WHERE id = ?", (client_id,))
            conn.commit()
            return cur.rowcount == 1

    # --- Normalized Client Fallback Centers & Audit Trail ---

    def add_fallback_center(
        self,
        client_id: int,
        location_code: str,
        *,
        priority: int = 10,
        allow_booking: bool = True,
        enabled: bool = True,
    ) -> dict[str, Any]:
        loc = location_code.strip()
        if not loc:
            raise ValueError("location_code cannot be empty.")
        now = _utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO client_fallback_centers (
                    client_id, location_code, priority, allow_booking, enabled, created_at, revoked_at
                ) VALUES (?, ?, ?, ?, ?, ?, '')
                ON CONFLICT(client_id, location_code) DO UPDATE SET
                    priority = excluded.priority,
                    allow_booking = excluded.allow_booking,
                    enabled = excluded.enabled,
                    revoked_at = CASE WHEN excluded.enabled = 1 THEN '' ELSE ? END
                """,
                (client_id, loc, int(priority), 1 if allow_booking else 0, 1 if enabled else 0, now, now),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM client_fallback_centers WHERE client_id = ? AND location_code = ?",
                (client_id, loc),
            ).fetchone()
        return dict(row)

    def list_fallback_centers(self, client_id: int, *, authorized_for_booking_only: bool = False) -> list[dict[str, Any]]:
        clause = "AND enabled = 1 AND allow_booking = 1" if authorized_for_booking_only else ""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM client_fallback_centers WHERE client_id = ? {clause} ORDER BY priority ASC, id ASC",
                (client_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_all_fallback_centers_by_client(self) -> dict[int, list[dict[str, Any]]]:
        """Batch-fetch all configured fallback centers grouped by client_id for UI rendering."""
        grouped: dict[int, list[dict[str, Any]]] = {}
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM client_fallback_centers ORDER BY client_id ASC, priority ASC, id ASC"
            ).fetchall()
        for r in rows:
            d = dict(r)
            grouped.setdefault(int(d["client_id"]), []).append(d)
        return grouped

    def update_fallback_center(
        self,
        client_id: int,
        location_code: str,
        *,
        priority: int | None = None,
        allow_booking: bool | None = None,
        enabled: bool | None = None,
    ) -> dict[str, Any] | None:
        loc = location_code.strip()
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM client_fallback_centers WHERE client_id = ? AND location_code = ?",
                (client_id, loc),
            ).fetchone()
            if not existing:
                return None
            new_priority = int(priority) if priority is not None else int(existing["priority"])
            new_allow = (1 if allow_booking else 0) if allow_booking is not None else int(existing["allow_booking"])
            new_enabled = (1 if enabled else 0) if enabled is not None else int(existing["enabled"])
            revoked_at = "" if new_enabled == 1 else (existing["revoked_at"] or _utc_now())
            conn.execute(
                """
                UPDATE client_fallback_centers
                SET priority = ?, allow_booking = ?, enabled = ?, revoked_at = ?
                WHERE client_id = ? AND location_code = ?
                """,
                (new_priority, new_allow, new_enabled, revoked_at, client_id, loc),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM client_fallback_centers WHERE client_id = ? AND location_code = ?",
                (client_id, loc),
            ).fetchone()
        return dict(row) if row else None

    def revoke_fallback_center(self, client_id: int, location_code: str) -> bool:
        now = _utc_now()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "UPDATE client_fallback_centers SET enabled = 0, allow_booking = 0, revoked_at = ? WHERE client_id = ? AND location_code = ?",
                (now, client_id, location_code.strip()),
            )
            conn.commit()
            return cur.rowcount == 1

    def record_fallback_audit(
        self,
        client_id: int,
        route_code: str,
        location_code: str,
        decision: str,
        reason: str = "",
    ) -> None:
        now = _utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO fallback_audit_events (client_id, route_code, location_code, decision, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (client_id, route_code, location_code, decision, reason, now),
            )
            conn.commit()

    def list_fallback_audits(self, client_id: int | None = None) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if client_id is not None:
                rows = conn.execute(
                    "SELECT * FROM fallback_audit_events WHERE client_id = ? ORDER BY id ASC",
                    (client_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM fallback_audit_events ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]

    def get_deduplicated_poll_targets(self, routes_meta: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        """Group all QUEUED clients by unique (route_code, location_code, category_code, sub_category_code).

        Strict rule: never invent fallback center/category codes — clients missing explicit
        route_code, location_code, or category_code are skipped until configured by staff.
        """
        queued = self.list_clients(status="QUEUED")
        grouped: dict[tuple[str, str, str, str], dict[str, Any]] = {}

        for client in queued:
            route_code = (client.get("route_code") or "").strip()
            loc = (client.get("location_code") or "").strip()
            cat = (client.get("category_code") or "").strip()
            subcat = (client.get("sub_category_code") or "").strip()
            if not route_code or route_code not in routes_meta or not loc or not cat:
                continue
            key = (route_code, loc, cat, subcat)

            if key not in grouped:
                grouped[key] = {
                    "route_code": route_code,
                    "location_code": loc,
                    "category_code": cat,
                    "sub_category_code": subcat,
                    "client_ids": [],
                    "clients": [],
                }
            grouped[key]["client_ids"].append(client["id"])
            grouped[key]["clients"].append(client)

        return list(grouped.values())

    def find_matching_client(
        self,
        route_code: str,
        location_code: str,
        category_code: str,
        *,
        sub_category_code: str | None = None,
        earliest_date: str | None = None,
    ) -> dict[str, Any] | None:
        """Pick the highest-priority QUEUED client matching route, center, category, sub-category, and date window."""
        queued = self.list_clients(status="QUEUED", route_code=route_code)
        for client in queued:
            c_loc = (client.get("location_code") or "").strip()
            c_cat = (client.get("category_code") or "").strip()
            c_sub = (client.get("sub_category_code") or "").strip()
            if c_loc and location_code and c_loc != location_code:
                continue
            if c_cat and category_code and c_cat != category_code:
                continue
            if c_sub and sub_category_code and c_sub != sub_category_code:
                continue
            if earliest_date:
                d_from = (client.get("date_from") or "").strip()
                d_to = (client.get("date_to") or "").strip()
                norm_date = str(earliest_date).strip()[:10]
                if len(norm_date) == 10 and norm_date[4] == "-":
                    if d_from and norm_date < d_from:
                        continue
                    if d_to and norm_date > d_to:
                        continue
            return client
        return None

    def set_lease_id(self, client_id: int, lease_id: str) -> dict[str, Any] | None:
        now = _utc_now()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "UPDATE clients SET lease_id = ?, updated_at = ? WHERE id = ?",
                (lease_id.strip(), now, client_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
        return self.get_client(client_id)

    def count_active_by_route(self, route_code: str) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM clients
                WHERE route_code = ? AND status IN ('QUEUED', 'BOOKING', 'AWAITING_OTP', 'AWAITING_PAYMENT')
                """,
                (route_code.strip(),),
            ).fetchone()
            return int(row["cnt"]) if row else 0
