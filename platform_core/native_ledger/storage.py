"""Typed storage boundary for the Native Ledger."""
import json

from contextlib import contextmanager
from typing import ContextManager, Optional, Protocol
from decimal import Decimal

from platform_core.native_ledger.contracts import ActivityRecordRequest, ActivityRecord


class StorageTransaction(Protocol):
    """Typed operations available inside one storage transaction."""
    def get_idempotency_record(self, operation_id: str) -> Optional[dict]: ...
    def insert_idempotency_record(
        self,
        operation_id: str,
        request_hash: str,
        result_json: str,
        created_at: str,
    ) -> None: ...
    def get_outbox_record(self, tracking_id: str) -> Optional[dict]: ...
    def list_recoverable_outbox(self, now: str, limit: int = 100) -> tuple[dict, ...]: ...
    def claim_outbox(self, tracking_id: str, lease_owner: str, now: str, lease_expires_at: str) -> bool: ...
    def insert_outbox_record(
        self,
        tracking_id: str,
        operation_id: str,
        destination: str,
        payload_json: str,
        created_at: str,
    ) -> None: ...
    def transition_outbox(
        self,
        tracking_id: str,
        expected_status: str,
        new_status: str,
        updated_at: str,
        last_error: Optional[str] = None,
        lease_owner: Optional[str] = None,
    ) -> None: ...
    def operation_exists(self, operation_id: str) -> bool: ...
    def get_transaction(self, operation_id: str) -> Optional[dict]: ...
    def get_compensation_by_original(
        self, original_operation_id: str
    ) -> Optional[dict]: ...
    def insert_compensation(
        self, compensation_operation_id: str,
        original_operation_id: str, reason: str,
    ) -> None: ...
    def get_balance(self, account: str) -> int: ...
    def delete_balance(self, account: str) -> None: ...
    def set_ledger_meta(self, key: str, value: str) -> None: ...
    def insert_operation(
        self, operation_id: str, operation_type: str = "TRANSFER"
    ) -> None: ...
    def insert_issuance(
        self, tx_id: str, recipient: str, amount: int,
        requested_value: Optional[str] = None,
        requested_unit_code: Optional[str] = None,
        pricing_decision_at: Optional[str] = None,
        price_valid_from: Optional[str] = None,
        price_valid_until: Optional[str] = None,
        executed_at: Optional[str] = None,
    ) -> None: ...
    def set_balance(self, account: str, amount: int) -> None: ...
    def insert_transfer(
        self, operation_id: str, sender: str, recipient: str, amount: int,
        requested_value: Optional[str] = None,
        requested_unit_code: Optional[str] = None,
        pricing_decision_at: Optional[str] = None,
        price_valid_from: Optional[str] = None,
        price_valid_until: Optional[str] = None,
        executed_at: Optional[str] = None,
    ) -> None: ...
    def insert_fee_payment(self, values: tuple) -> None: ...
    def insert_activity_record(self, request: ActivityRecordRequest) -> ActivityRecord: ...
    def get_activity_record(self, transaction_id: str) -> Optional[ActivityRecord]: ...
    def list_activity_records(self, user_id: str) -> tuple[ActivityRecord, ...]: ...
    def load_ledger_state(self) -> dict: ...
    def get_release_issuance(self, tx_id: str) -> Optional[dict]: ...
    def get_release_stage_state(self, stage_number: int) -> Optional[dict]: ...
    def get_release_stage_totals(self) -> tuple: ...
    def insert_release_issuance(
        self, tx_id: str, stage_number: int, amount: int,
        recorded_at: str,
    ) -> None: ...
    def set_release_stage_issued_amount(
        self, stage_number: int, amount: int
    ) -> None: ...


class StorageBackend(Protocol):
    """Backend contract without exposing connections or SQL."""

    def prepare(self) -> None: ...
    def begin(
        self, immediate: bool = True
    ) -> ContextManager[StorageTransaction]: ...


class SQLiteStorageTransaction:
    """SQLite implementation of typed storage operations."""

    def get_idempotency_record(self, operation_id):
        cursor = self.__connection.execute(
            """
            SELECT operation_id, request_hash, result_json, created_at
            FROM ledger_idempotency
            WHERE operation_id = ?
            """,
            (operation_id,),
        )
        row = cursor.fetchone()

        return (
            dict(zip((column[0] for column in cursor.description), row))
            if row is not None else None
        )

    def insert_idempotency_record(
        self, operation_id, request_hash, result_json, created_at
    ):
        if not all(
            isinstance(value, str) and value.strip()
            for value in (operation_id, request_hash, result_json, created_at)
        ):
            raise ValueError("Invalid idempotency record")

        json.loads(result_json)

        self.__connection.execute(
            """
            INSERT INTO ledger_idempotency (
                operation_id, request_hash, result_json, created_at
            ) VALUES (?, ?, ?, ?)
            """,
            (operation_id, request_hash, result_json, created_at),
        )

    def get_outbox_record(self, tracking_id):
        cursor = self.__connection.execute(
            """
            SELECT tracking_id, operation_id, destination,
                   payload_json, status, attempts,
                   created_at, updated_at, last_error
            FROM ledger_outbox
            WHERE tracking_id = ?
            """,
            (tracking_id,),
        )
        row = cursor.fetchone()

        return (
            dict(zip((column[0] for column in cursor.description), row))
            if row is not None else None
        )

    def list_recoverable_outbox(self, now, limit=100):
        if not isinstance(now, str) or not now.strip():
            raise ValueError("now must be a non-empty string")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be positive")

        rows = self.__connection.execute(
            """
            SELECT tracking_id, operation_id, destination,
                   payload_json, status, attempts, created_at,
                   updated_at, last_error, lease_owner, lease_expires_at
            FROM ledger_outbox
            WHERE status = 'PENDING'
               OR (status = 'PROCESSING'
                   AND lease_expires_at IS NOT NULL
                   AND lease_expires_at <= ?)
            ORDER BY created_at, tracking_id
            LIMIT ?
            """,
            (now, limit),
        ).fetchall()

        columns = (
            "tracking_id", "operation_id", "destination",
            "payload_json", "status", "attempts", "created_at",
            "updated_at", "last_error", "lease_owner", "lease_expires_at",
        )
        return tuple(dict(zip(columns, row)) for row in rows)

    def claim_outbox(self, tracking_id, lease_owner, now, lease_expires_at):
        values = (tracking_id, lease_owner, now, lease_expires_at)
        if not all(isinstance(v, str) and v.strip() for v in values):
            raise ValueError("Invalid Outbox lease")
        if lease_expires_at <= now:
            raise ValueError("Lease expiry must be later than now")

        cursor = self.__connection.execute(
            """
            UPDATE ledger_outbox
            SET status = 'PROCESSING',
                lease_owner = ?,
                lease_expires_at = ?,
                updated_at = ?,
                attempts = attempts + 1
            WHERE tracking_id = ?
              AND (
                  status = 'PENDING'
                  OR (status = 'PROCESSING'
                      AND lease_expires_at IS NOT NULL
                      AND lease_expires_at <= ?)
              )
            """,
            (lease_owner, lease_expires_at, now, tracking_id, now),
        )
        return cursor.rowcount == 1

    def insert_outbox_record(
        self,
        tracking_id,
        operation_id,
        destination,
        payload_json,
        created_at,
    ):
        if not all(
            isinstance(value, str) and value.strip()
            for value in (
                tracking_id,
                operation_id,
                destination,
                payload_json,
                created_at,
            )
        ):
            raise ValueError("Invalid outbox record")

        json.loads(payload_json)

        self.__connection.execute(
            """
            INSERT INTO ledger_outbox (
                tracking_id, operation_id, destination,
                payload_json, status, attempts,
                created_at, updated_at, last_error
            ) VALUES (?, ?, ?, ?, 'PENDING', 0, ?, ?, NULL)
            """,
            (
                tracking_id,
                operation_id,
                destination,
                payload_json,
                created_at,
                created_at,
            ),
        )

    def transition_outbox(
        self,
        tracking_id,
        expected_status,
        new_status,
        updated_at,
        last_error=None,
        lease_owner=None,
    ):
        allowed = {
            "PENDING": {"PROCESSING"},
            "PROCESSING": {"COMPLETED", "FAILED", "PENDING"},
            "FAILED": {"PENDING"},
            "COMPLETED": set(),
        }

        if new_status not in allowed.get(expected_status, set()):
            raise ValueError("Invalid outbox status transition")

        if not all(
            isinstance(value, str) and value.strip()
            for value in (tracking_id, expected_status, new_status, updated_at)
        ):
            raise ValueError("Invalid outbox transition")

        cursor = self.__connection.execute(
            """
            UPDATE ledger_outbox
            SET status = ?,
                updated_at = ?,
                last_error = ?,
                attempts = attempts + ?,
                lease_owner = CASE WHEN ? IN ('COMPLETED', 'FAILED') THEN NULL ELSE lease_owner END,
                lease_expires_at = CASE WHEN ? IN ('COMPLETED', 'FAILED') THEN NULL ELSE lease_expires_at END
            WHERE tracking_id = ? AND status = ?
              AND (
                (? IS NULL AND lease_owner IS NULL)
                OR (
                    ? IS NOT NULL
                    AND lease_owner = ?
                    AND lease_expires_at > ?
                )
              )
            """,
            (
                new_status,
                updated_at,
                last_error,
                1 if new_status == "PROCESSING" else 0,
                new_status,
                new_status,
                tracking_id,
                expected_status,
                lease_owner,
                lease_owner,
                lease_owner,
                updated_at,
            ),
        )

        if cursor.rowcount != 1:
            raise ValueError(
                "Outbox record missing or status changed concurrently"
            )

    def __init__(self, connection):
        self.__connection = connection

    def operation_exists(self, operation_id):
        row = self.__connection.execute(
            "SELECT 1 FROM ledger_operations WHERE tx_id = ?",
            (operation_id,),
        ).fetchone()
        return row is not None

    def get_compensation_by_original(self, original_operation_id):
        row = self.__connection.execute(
            """
            SELECT compensation_operation_id, original_operation_id, reason
            FROM ledger_compensations
            WHERE original_operation_id = ?
            """,
            (original_operation_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "compensation_operation_id": row[0],
            "original_operation_id": row[1],
            "reason": row[2],
        }

    def rebuild_balance_projection(self):
        """Rebuild balances exclusively from immutable Native Ledger records."""
        balances = {}
        transfers = {}

        def parse_amount(value, field, allow_zero=False):
            if isinstance(value, bool):
                raise ValueError(f"invalid {field}")
            if isinstance(value, int):
                amount = value
            elif isinstance(value, str) and value.isascii() and value.isdigit():
                amount = int(value)
            else:
                raise ValueError(f"invalid {field}")
            if amount < 0 or (amount == 0 and not allow_zero):
                raise ValueError(f"invalid {field}")
            return amount

        def apply(account, delta):
            if not isinstance(account, str) or not account.strip():
                raise ValueError("invalid ledger account in source records")
            balances[account] = balances.get(account, 0) + delta

        issuance_rows = self.__connection.execute(
            "SELECT tx_id, recipient, amount FROM ledger_issuances"
        ).fetchall()

        transfer_rows = self.__connection.execute(
            "SELECT tx_id, sender, recipient, amount FROM ledger_transfers"
        ).fetchall()

        fee_rows = self.__connection.execute(
            """SELECT tx_id, payer, transfer_recipient,
                      fee_recipient, fee_base_units
               FROM ledger_fee_payments"""
        ).fetchall()

        compensation_rows = self.__connection.execute(
            """SELECT original_operation_id
               FROM ledger_compensations"""
        ).fetchall()

        operation_ids = set()

        for tx_id, recipient, raw_amount in issuance_rows:
            if not isinstance(tx_id, str) or not tx_id.strip():
                raise ValueError("invalid issuance operation ID")
            if tx_id in operation_ids:
                raise ValueError("duplicate source operation ID")
            operation_ids.add(tx_id)
            amount = parse_amount(raw_amount, "issuance amount")
            apply(recipient, amount)

        for tx_id, sender, recipient, raw_amount in transfer_rows:
            if not isinstance(tx_id, str) or not tx_id.strip():
                raise ValueError("invalid transfer operation ID")
            if tx_id in operation_ids:
                raise ValueError("duplicate source operation ID")
            operation_ids.add(tx_id)
            amount = parse_amount(raw_amount, "transfer amount")
            transfers[tx_id] = (sender, recipient, amount)
            apply(sender, -amount)
            apply(recipient, amount)

        fees = {}
        for tx_id, payer, transfer_recipient, fee_recipient, raw_fee in fee_rows:
            if tx_id not in transfers:
                raise ValueError("fee record has no matching transfer")
            sender, recipient, _ = transfers[tx_id]
            if payer != sender or transfer_recipient != recipient:
                raise ValueError("fee record does not match its transfer")
            if tx_id in fees:
                raise ValueError("duplicate fee record")
            fee = parse_amount(raw_fee, "fee amount", allow_zero=True)
            fees[tx_id] = (payer, fee_recipient, fee)
            apply(payer, -fee)
            apply(fee_recipient, fee)

        compensated = set()
        for (original_operation_id,) in compensation_rows:
            if original_operation_id in compensated:
                raise ValueError("duplicate compensation for original transfer")
            original = transfers.get(original_operation_id)
            if original is None:
                raise ValueError("compensation has no matching transfer")
            compensated.add(original_operation_id)

            sender, recipient, amount = original
            apply(sender, amount)
            apply(recipient, -amount)

            fee_data = fees.get(original_operation_id)
            if fee_data is not None:
                payer, fee_recipient, fee = fee_data
                apply(payer, fee)
                apply(fee_recipient, -fee)

        negative_accounts = [
            account for account, amount in balances.items() if amount < 0
        ]
        if negative_accounts:
            raise ValueError("source records produce negative projected balances")

        # Replace the entire mutable projection inside the caller's transaction.
        self.__connection.execute("DELETE FROM ledger_balances")
        for account in sorted(balances):
            self.__connection.execute(
                """INSERT INTO ledger_balances(account, amount)
                   VALUES (?, ?)""",
                (account, str(balances[account])),
            )

        return {
            "account_count": len(balances),
            "balances": tuple(
                (account, balances[account]) for account in sorted(balances)
            ),
        }

    def get_balance(self, account):
        row = self.__connection.execute(
            "SELECT amount FROM ledger_balances WHERE account = ?",
            (account,),
        ).fetchone()
        return int(row[0]) if row is not None else 0

    def get_transaction(self, operation_id):
        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError("operation_id must be a non-empty string")

        operations = self.__connection.execute(
            "SELECT operation_type FROM ledger_operations WHERE tx_id = ?",
            (operation_id,),
        ).fetchall()

        if not operations:
            return None
        if len(operations) != 1:
            raise ValueError("inconsistent ledger operation record")

        operation_type = operations[0][0]
        if operation_type not in ("TRANSFER", "ISSUANCE"):
            raise ValueError("unsupported ledger operation type")

        temporal_names = (
            "pricing_decision_at",
            "price_valid_from",
            "price_valid_until",
            "executed_at",
        )

        def temporal_select(table):
            columns = {
                row[1] for row in self.__connection.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            }
            return ", ".join(
                name if name in columns else f"NULL AS {name}"
                for name in temporal_names
            )

        transfers = self.__connection.execute(
            f"""SELECT sender, recipient, amount, requested_value,
                       requested_unit_code, {temporal_select("ledger_transfers")}
                FROM ledger_transfers WHERE tx_id = ?""",
            (operation_id,),
        ).fetchall()
        issuances = self.__connection.execute(
            f"""SELECT recipient, amount, requested_value,
                       requested_unit_code, {temporal_select("ledger_issuances")}
                FROM ledger_issuances WHERE tx_id = ?""",
            (operation_id,),
        ).fetchall()
        fees = self.__connection.execute(
            """SELECT payer, transfer_recipient, fee_recipient,
                      operation_type, resource_units, fee_drika, fee_base_units
               FROM ledger_fee_payments WHERE tx_id = ?""",
            (operation_id,),
        ).fetchall()

        def require_text(name, value):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"inconsistent transaction: invalid {name}")
            return value

        def require_requested_metadata(value, unit_code):
            if (value is None) != (unit_code is None):
                raise ValueError(
                    "inconsistent transaction: incomplete requested metadata"
                )
            if value is not None:
                require_text("requested_value", value)
                require_text("requested_unit_code", unit_code)
            return value, unit_code

        def require_integer(name, value, positive=False):
            try:
                parsed = int(value)
            except (TypeError, ValueError, OverflowError):
                raise ValueError(
                    f"inconsistent transaction: invalid {name}"
                ) from None
            if str(parsed) != str(value).strip():
                raise ValueError(
                    f"inconsistent transaction: invalid {name}"
                )
            if positive and parsed <= 0:
                raise ValueError(
                    f"inconsistent transaction: invalid {name}"
                )
            if not positive and parsed < 0:
                raise ValueError(
                    f"inconsistent transaction: invalid {name}"
                )
            return parsed

        if operation_type == "ISSUANCE":
            if len(issuances) != 1 or transfers or fees:
                raise ValueError("inconsistent issuance record")

            (
                recipient, amount, requested_value, requested_unit_code,
                pricing_decision_at, price_valid_from,
                price_valid_until, executed_at,
            ) = issuances[0]
            requested_value, requested_unit_code = require_requested_metadata(
                requested_value, requested_unit_code
            )
            return {
                "operation_id": operation_id,
                "operation_type": "ISSUANCE",
                "sender": None,
                "recipient": require_text("recipient", recipient),
                "amount_base_units": require_integer(
                    "amount_base_units", amount, positive=True
                ),
                "requested_value": requested_value,
                "requested_unit_code": requested_unit_code,
                "pricing_decision_at": pricing_decision_at,
                "price_valid_from": price_valid_from,
                "price_valid_until": price_valid_until,
                "executed_at": executed_at,
                "fee_details": None,
            }

        if len(transfers) != 1 or issuances or len(fees) > 1:
            raise ValueError("inconsistent transfer record")

        (
            sender, recipient, amount, requested_value, requested_unit_code,
            pricing_decision_at, price_valid_from,
            price_valid_until, executed_at,
        ) = transfers[0]
        requested_value, requested_unit_code = require_requested_metadata(
            requested_value, requested_unit_code
        )
        sender = require_text("sender", sender)
        recipient = require_text("recipient", recipient)
        if sender == recipient:
            raise ValueError("inconsistent transfer parties")

        fee_details = None
        if fees:
            (
                payer, transfer_recipient, fee_recipient,
                fee_operation_type, resource_units, fee_drika,
                fee_base_units,
            ) = fees[0]

            if (
                payer != sender
                or transfer_recipient != recipient
            ):
                raise ValueError("inconsistent transfer fee parties")

            fee_recipient = require_text("fee_recipient", fee_recipient)
            if fee_recipient in (sender, recipient):
                raise ValueError("inconsistent fee recipient")

            fee_details = {
                "fee_recipient": fee_recipient,
                "fee_drika": require_integer("fee_drika", fee_drika),
                "fee_base_units": require_integer(
                    "fee_base_units", fee_base_units
                ),
                "operation_type": require_text(
                    "fee operation_type", fee_operation_type
                ),
                "resource_units": require_integer(
                    "resource_units", resource_units
                ),
            }

        return {
            "operation_id": operation_id,
            "operation_type": "TRANSFER",
            "sender": sender,
            "recipient": recipient,
            "amount_base_units": require_integer(
                "amount_base_units", amount, positive=True
            ),
            "requested_value": requested_value,
            "requested_unit_code": requested_unit_code,
            "pricing_decision_at": pricing_decision_at,
            "price_valid_from": price_valid_from,
            "price_valid_until": price_valid_until,
            "executed_at": executed_at,
            "fee_details": fee_details,
        }

    def get_release_issuance(self, tx_id):
        row = self.__connection.execute(
            """
            SELECT tx_id, stage_number, amount, recorded_at
            FROM release_issuance_records
            WHERE tx_id = ?
            """,
            (tx_id,),
        ).fetchone()

        if row is None:
            return None

        return {
            "tx_id": row[0],
            "stage_number": int(row[1]),
            "amount": int(row[2]),
            "recorded_at": row[3],
        }

    def get_release_stage_state(self, stage_number):
        row = self.__connection.execute(
            """
            SELECT stage_number, started_on, issued_amount
            FROM release_stage_state
            WHERE stage_number = ?
            """,
            (stage_number,),
        ).fetchone()

        if row is None:
            return None

        return {
            "stage_number": int(row[0]),
            "started_on": row[1],
            "issued_amount": int(row[2]),
        }

    def get_release_stage_totals(self):
        rows = self.__connection.execute(
            "SELECT issued_amount FROM release_stage_state"
        ).fetchall()
        return tuple(int(row[0]) for row in rows)

    def insert_release_issuance(
        self, tx_id, stage_number, amount, recorded_at
    ):
        self.__connection.execute(
            """
            INSERT INTO release_issuance_records
                (tx_id, stage_number, amount, recorded_at)
            VALUES (?, ?, ?, ?)
            """,
            (tx_id, stage_number, str(amount), recorded_at),
        )

    def set_release_stage_issued_amount(self, stage_number, amount):
        self.__connection.execute(
            """
            UPDATE release_stage_state
            SET issued_amount = ?
            WHERE stage_number = ?
            """,
            (str(amount), stage_number),
        )

    def load_ledger_state(self):
        meta = dict(self.__connection.execute(
            "SELECT key, value FROM ledger_meta"
        ).fetchall())

        balances = self.__connection.execute(
            "SELECT account, amount FROM ledger_balances"
        ).fetchall()

        temporal_columns = (
            "pricing_decision_at",
            "price_valid_from",
            "price_valid_until",
            "executed_at",
        )

        def load_operation_records(table, base_columns):
            available = {
                row[1]
                for row in self.__connection.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            }
            selected = list(base_columns)
            selected.extend(
                name if name in available else f"NULL AS {name}"
                for name in temporal_columns
            )
            query = (
                f"SELECT {', '.join(selected)} FROM {table}"
            )
            return self.__connection.execute(query).fetchall()

        transfers = load_operation_records(
            "ledger_transfers",
            (
                "tx_id", "sender", "recipient", "amount",
                "requested_value", "requested_unit_code",
            ),
        )

        issuances = load_operation_records(
            "ledger_issuances",
            (
                "tx_id", "recipient", "amount",
                "requested_value", "requested_unit_code",
            ),
        )

        fee_payments = self.__connection.execute(
            """
            SELECT tx_id, payer, transfer_recipient, fee_recipient,
                   operation_type, resource_units, fee_drika, fee_base_units
            FROM ledger_fee_payments
            """
        ).fetchall()

        return {
            "initialized": meta.get("initialized"),
            "issued_supply": meta.get("issued_supply"),
            "balances": tuple(balances),
            "transfers": tuple(transfers),
            "issuances": tuple(issuances),
            "fee_payments": tuple(fee_payments),
        }

    def delete_balance(self, account):
        self.__connection.execute(
            "DELETE FROM ledger_balances WHERE account = ?",
            (account,),
        )

    def set_ledger_meta(self, key, value):
        self.__connection.execute(
            """
            INSERT INTO ledger_meta(key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )

    def insert_operation(self, operation_id, operation_type="TRANSFER"):
        self.__connection.execute(
            """
            INSERT INTO ledger_operations (tx_id, operation_type)
            VALUES (?, ?)
            """,
            (operation_id, operation_type),
        )

    def _insert_operation_record(
        self, table, base_columns, base_values,
        requested_value, requested_unit_code,
        pricing_decision_at, price_valid_from,
        price_valid_until, executed_at,
    ):
        if (requested_value is None) != (requested_unit_code is None):
            raise ValueError(
                "requested value and unit code must be provided together"
            )

        temporal_values = {
            "pricing_decision_at": pricing_decision_at,
            "price_valid_from": price_valid_from,
            "price_valid_until": price_valid_until,
            "executed_at": executed_at,
        }

        columns = {
            row[1] for row in self.__connection.execute(
                f"PRAGMA table_info({table})"
            ).fetchall()
        }

        requested_columns = ("requested_value", "requested_unit_code")
        has_requested = set(requested_columns).issubset(columns)

        if requested_value is not None and not has_requested:
            raise RuntimeError(
                f"Legacy {table} schema cannot persist AD008 metadata"
            )

        for name, value in temporal_values.items():
            if value is not None and name not in columns:
                raise RuntimeError(
                    f"Legacy {table} schema cannot persist AD013 field: {name}"
                )

        insert_columns = list(base_columns)
        insert_values = list(base_values)

        if has_requested:
            insert_columns.extend(requested_columns)
            insert_values.extend((requested_value, requested_unit_code))

        for name, value in temporal_values.items():
            if name in columns:
                insert_columns.append(name)
                insert_values.append(value)

        placeholders = ", ".join("?" for _ in insert_columns)
        column_sql = ", ".join(insert_columns)

        self.__connection.execute(
            f"INSERT INTO {table} ({column_sql}) VALUES ({placeholders})",
            tuple(insert_values),
        )

    def insert_issuance(
        self, tx_id, recipient, amount,
        requested_value=None, requested_unit_code=None,
        pricing_decision_at=None, price_valid_from=None,
        price_valid_until=None, executed_at=None,
    ):
        self._insert_operation_record(
            "ledger_issuances",
            ("tx_id", "recipient", "amount"),
            (tx_id, recipient, str(amount)),
            requested_value, requested_unit_code,
            pricing_decision_at, price_valid_from,
            price_valid_until, executed_at,
        )

    def set_balance(self, account, amount):
        self.__connection.execute(
            """
            INSERT INTO ledger_balances (account, amount)
            VALUES (?, ?)
            ON CONFLICT(account)
            DO UPDATE SET amount = excluded.amount
            """,
            (account, str(amount)),
        )

    def insert_transfer(
        self, operation_id, sender, recipient, amount,
        requested_value=None, requested_unit_code=None,
        pricing_decision_at=None, price_valid_from=None,
        price_valid_until=None, executed_at=None,
    ):
        self._insert_operation_record(
            "ledger_transfers",
            ("tx_id", "sender", "recipient", "amount"),
            (operation_id, sender, recipient, str(amount)),
            requested_value, requested_unit_code,
            pricing_decision_at, price_valid_from,
            price_valid_until, executed_at,
        )

    def insert_fee_payment(self, values):
        self.__connection.execute(
            """
            INSERT INTO ledger_fee_payments (
                tx_id, payer, transfer_recipient, fee_recipient,
                operation_type, resource_units, fee_drika, fee_base_units
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )

    def insert_compensation(
        self, compensation_operation_id, original_operation_id, reason
    ):
        self.__connection.execute(
            """
            INSERT INTO ledger_compensations (
                compensation_operation_id, original_operation_id, reason
            )
            VALUES (?, ?, ?)
            """,
            (compensation_operation_id, original_operation_id, reason),
        )

    @staticmethod
    def _activity_record_from_row(row):
        if row is None:
            return None
        return ActivityRecord(
            transaction_id=row[0],
            event_id=row[1],
            user_id=row[2],
            amount=Decimal(row[3]),
            currency=row[4],
            transaction_type=row[5],
            timestamp=row[6],
            metadata_json=row[7],
        )

    def insert_activity_record(self, request):
        if not isinstance(request, ActivityRecordRequest):
            raise TypeError("request must be an ActivityRecordRequest")

        self.__connection.execute(
            """
            INSERT INTO ledger_activity_records (
                transaction_id, event_id, user_id, amount,
                currency, transaction_type, timestamp, metadata_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request.transaction_id,
                request.event_id,
                request.user_id,
                str(request.amount),
                request.currency,
                request.transaction_type,
                request.timestamp,
                request.metadata_json,
            ),
        )
        return ActivityRecord(
            transaction_id=request.transaction_id,
            event_id=request.event_id,
            user_id=request.user_id,
            amount=request.amount,
            currency=request.currency,
            transaction_type=request.transaction_type,
            timestamp=request.timestamp,
            metadata_json=request.metadata_json,
        )

    def get_activity_record(self, transaction_id):
        row = self.__connection.execute(
            """
            SELECT transaction_id, event_id, user_id, amount,
                   currency, transaction_type, timestamp, metadata_json
            FROM ledger_activity_records
            WHERE transaction_id = ?
            """,
            (transaction_id,),
        ).fetchone()
        return self._activity_record_from_row(row)

    def list_activity_records(self, user_id):
        rows = self.__connection.execute(
            """
            SELECT transaction_id, event_id, user_id, amount,
                   currency, transaction_type, timestamp, metadata_json
            FROM ledger_activity_records
            WHERE user_id = ?
            ORDER BY rowid
            """,
            (user_id,),
        ).fetchall()
        return tuple(self._activity_record_from_row(row) for row in rows)


class SQLiteStorageBackend:
    """Owns SQLite connections and transaction lifecycle."""

    def __init__(self, database_engine):
        self.__engine = database_engine

    def prepare(self):
        """Prepare and validate the database inside the storage boundary."""
        pooled = self.__engine.raw_connection()
        connection = pooled.driver_connection

        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA journal_mode = WAL")
            self._validate_schema(connection)
        finally:
            pooled.close()

    @staticmethod
    def _validate_schema(connection):
        required = {
            "ledger_meta": {
                "key": "TEXT",
                "value": "TEXT",
            },
            "ledger_balances": {
                "account": "TEXT",
                "amount": "TEXT",
            },
            "ledger_transfers": {
                "tx_id": "TEXT",
                "sender": "TEXT",
                "recipient": "TEXT",
                "amount": "TEXT",
            },
            "ledger_issuances": {
                "tx_id": "TEXT",
                "recipient": "TEXT",
                "amount": "TEXT",
            },
            "ledger_fee_payments": {
                "tx_id": "TEXT",
                "payer": "TEXT",
                "transfer_recipient": "TEXT",
                "fee_recipient": "TEXT",
                "operation_type": "TEXT",
                "resource_units": "INTEGER",
                "fee_drika": "TEXT",
                "fee_base_units": "TEXT",
            },
            "ledger_activity_records": {
                "transaction_id": "TEXT",
                "event_id": "TEXT",
                "user_id": "TEXT",
                "amount": "TEXT",
                "currency": "TEXT",
                "transaction_type": "TEXT",
                "timestamp": "TEXT",
                "metadata_json": "TEXT",
            },
            "ledger_operations": {
                "tx_id": "TEXT",
                "operation_type": "TEXT",
            },
            "ledger_compensations": {
                "compensation_operation_id": "TEXT",
                "original_operation_id": "TEXT",
                "reason": "TEXT",
            },
            "ledger_outbox": {
                "tracking_id": "TEXT",
                "operation_id": "TEXT",
                "destination": "TEXT",
                "payload_json": "TEXT",
                "status": "TEXT",
                "attempts": "INTEGER",
                "created_at": "TEXT",
                "updated_at": "TEXT",
                "last_error": "TEXT",
                "lease_owner": "TEXT",
                "lease_expires_at": "TEXT",
            },
        }

        for table, expected_columns in required.items():
            rows = connection.execute(
                f"PRAGMA table_info({table})"
            ).fetchall()

            actual_columns = {
                row[1]: str(row[2]).upper()
                for row in rows
            }

            if not actual_columns:
                raise ValueError(
                    f"persistent ledger schema is not migrated: missing {table}"
                )

            for column, expected_type in expected_columns.items():
                if actual_columns.get(column) != expected_type:
                    raise ValueError(
                        f"incompatible persistent ledger schema: "
                        f"{table}.{column} must be {expected_type}"
                    )

        operation_info = connection.execute(
            "PRAGMA table_info(ledger_operations)"
        ).fetchall()
        compensation_info = connection.execute(
            "PRAGMA table_info(ledger_compensations)"
        ).fetchall()

        operation_pk = {
            row[1] for row in operation_info if row[5] == 1
        }
        compensation_pk = {
            row[1] for row in compensation_info if row[5] == 1
        }
        if operation_pk != {"tx_id"}:
            raise ValueError("incompatible ledger_operations primary key")
        if compensation_pk != {"compensation_operation_id"}:
            raise ValueError("incompatible ledger_compensations primary key")

        unique_original = False
        for index in connection.execute(
            "PRAGMA index_list(ledger_compensations)"
        ).fetchall():
            if not index[2]:
                continue
            columns = [
                row[2] for row in connection.execute(
                    f"PRAGMA index_info({index[1]})"
                ).fetchall()
            ]
            if columns == ["original_operation_id"]:
                unique_original = True
                break

        if not unique_original:
            raise ValueError(
                "ledger_compensations.original_operation_id must be unique"
            )

        foreign_keys = connection.execute(
            "PRAGMA foreign_key_list(ledger_compensations)"
        ).fetchall()
        if not any(
            row[2] == "ledger_operations"
            and row[3] == "original_operation_id"
            and row[4] == "tx_id"
            for row in foreign_keys
        ):
            raise ValueError(
                "ledger_compensations original_operation_id foreign key is missing"
            )
    @contextmanager
    def begin(self, immediate=True):
        pooled_connection = self.__engine.raw_connection()
        connection = pooled_connection.driver_connection

        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute(
                "BEGIN IMMEDIATE" if immediate else "BEGIN"
            )
            yield SQLiteStorageTransaction(connection)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            pooled_connection.close()
