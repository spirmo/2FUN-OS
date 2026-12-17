"""OS-owned Native Ledger engine and storage transaction lifecycle."""

from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from db.database import engine as central_engine
from platform_core.native_ledger.transaction import LedgerTransaction
from platform_core.native_ledger.storage import SQLiteStorageBackend
from platform_core.native_ledger.contracts import (
    CompensationRequest,
    CompensationRecord,
    NativeLedgerIssueRequest,
    NativeLedgerIssuanceRecord,
    NativeLedgerTransferRequest,
    NativeLedgerTransferRecord,
    TransferWithFeeRequest,
    TransferWithFeeRecord,
    NativeLedgerFeeDetails,
    NativeLedgerTransactionRecord,
    DuplicateOperationError,
    InsufficientBalanceError,
)



class NativeLedgerEngine:
    """Owns Native Ledger transactions and storage connections."""

    def __init__(self, database_engine=None, owns_engine=False):
        self._engine = database_engine or central_engine
        self._owns_engine = owns_engine
        self._storage_backend = SQLiteStorageBackend(self._engine)

    @classmethod
    def for_database_path(cls, database_path):
        """Resolve a database path through the OS-owned backend factory."""
        path = str(database_path)

        if path != ":memory:":
            resolved = Path(path).expanduser().resolve()
            central_path = central_engine.url.database

            if central_path and resolved == Path(central_path).expanduser().resolve():
                return cls(central_engine)

            database_url = URL.create("sqlite", database=str(resolved))
            database_engine = create_engine(
                database_url,
                connect_args={"timeout": 30},
            )
        else:
            database_engine = create_engine(
                "sqlite://",
                connect_args={
                    "timeout": 30,
                    "check_same_thread": False,
                },
                poolclass=None,
            )

        return cls(database_engine, owns_engine=True)

    def prepare_storage(self):
        """Delegate database preparation to the storage backend."""
        self._storage_backend.prepare()
    def connect(self):
        """Acquire a storage connection owned by this engine."""
        pooled_connection = self._engine.raw_connection()
        try:
            raw_connection = pooled_connection.driver_connection
            raw_connection.execute("PRAGMA foreign_keys = ON")
            return pooled_connection
        except BaseException:
            pooled_connection.close()
            raise

    @contextmanager
    def storage_transaction(self, immediate=True):
        """Run a transaction and expose its connection to trusted adapters."""
        pooled_connection = self._engine.raw_connection()
        raw_connection = pooled_connection.driver_connection

        try:
            raw_connection.execute("PRAGMA foreign_keys = ON")
            if immediate:
                raw_connection.execute("BEGIN IMMEDIATE")
            else:
                raw_connection.execute("BEGIN")

            yield raw_connection
            raw_connection.commit()

        except BaseException:
            raw_connection.rollback()
            raise

        finally:
            pooled_connection.close()

    @contextmanager
    def transaction(self, immediate=True):
        """Run operations and participants in one engine-owned transaction."""
        with self._storage_backend.begin(immediate=immediate) as storage:
            transaction = LedgerTransaction(
                operation_handler=(
                    (lambda request: self._issue(storage, request))
                    if storage is not None else None
                ),
                read_handler=getattr(storage, "get_balance", None),
                transaction_read_handler=(
                    lambda operation_id: self._read_transaction(storage, operation_id)
                    if callable(getattr(storage, "get_transaction", None))
                    else None
                ),
                transfer_with_fee_handler=(
                    (lambda request: self._transfer_with_fee(storage, request))
                    if storage is not None else None
                ),
                transfer_handler=(
                    (lambda request: self._transfer(storage, request))
                    if storage is not None else None
                ),
                release_issuance_read_handler=getattr(storage, "get_release_issuance", None),
                release_stage_read_handler=getattr(storage, "get_release_stage_state", None),
                release_stage_totals_handler=getattr(storage, "get_release_stage_totals", None),
                release_issuance_write_handler=getattr(storage, "insert_release_issuance", None),
                release_stage_write_handler=getattr(storage, "set_release_stage_issued_amount", None),
                ledger_state_read_handler=getattr(storage, "load_ledger_state", None),
                balance_projection_rebuild_handler=getattr(storage, "rebuild_balance_projection", None),
                balance_delete_handler=getattr(storage, "delete_balance", None),
                ledger_meta_write_handler=getattr(storage, "set_ledger_meta", None),
                operation_insert_handler=getattr(storage, "insert_operation", None),
                transfer_insert_handler=getattr(storage, "insert_transfer", None),
                issuance_insert_handler=getattr(storage, "insert_issuance", None),
                balance_write_handler=getattr(storage, "set_balance", None),
                fee_payment_insert_handler=getattr(storage, "insert_fee_payment", None),
                activity_record_write_handler=getattr(storage, "insert_activity_record", None),
                activity_record_read_handler=getattr(storage, "get_activity_record", None),
                activity_records_by_user_handler=getattr(storage, "list_activity_records", None),
                compensation_handler=(
                    (lambda request: self._compensate(storage, request))
                    if storage is not None else None
                ),
                idempotency_read_handler=getattr(storage, "get_idempotency_record", None),
                idempotency_write_handler=getattr(storage, "insert_idempotency_record", None),
                outbox_read_handler=getattr(storage, "get_outbox_record", None),
                outbox_write_handler=getattr(storage, "insert_outbox_record", None),
                outbox_transition_handler=getattr(storage, "transition_outbox", None),
                outbox_list_recoverable_handler=getattr(
                    storage, "list_recoverable_outbox", None
                ),
                outbox_claim_handler=getattr(storage, "claim_outbox", None),
            )
            try:
                yield transaction
                transaction._execute_participants()
            finally:
                transaction.close()

    @staticmethod
    def _read_transaction(storage, operation_id):
        data = storage.get_transaction(operation_id)
        if data is None:
            return None
        if not isinstance(data, dict):
            raise ValueError("storage returned an invalid transaction record")

        values = dict(data)
        fee_data = values.pop("fee_details", None)
        if fee_data is not None:
            if not isinstance(fee_data, dict):
                raise ValueError("storage returned invalid fee details")
            values["fee_details"] = NativeLedgerFeeDetails(**fee_data)
        else:
            values["fee_details"] = None

        return NativeLedgerTransactionRecord(**values)

    @staticmethod
    def _issue(storage, request):
        if not isinstance(request, NativeLedgerIssueRequest):
            raise TypeError(
                "request must be a NativeLedgerIssueRequest"
            )

        if storage.operation_exists(request.operation_id):
            raise DuplicateOperationError(
                "operation ID has already been used"
            )

        balance = storage.get_balance(request.recipient)
        balance_after = balance + request.amount_base_units

        storage.insert_operation(request.operation_id, "ISSUANCE")
        storage.insert_issuance(
            request.operation_id,
            request.recipient,
            request.amount_base_units,
            request.requested_value,
            request.requested_unit_code,
        )
        storage.set_balance(request.recipient, balance_after)

        return NativeLedgerIssuanceRecord(
            operation_id=request.operation_id,
            recipient=request.recipient,
            amount_base_units=request.amount_base_units,
            balance_after=balance_after,
            requested_value=request.requested_value,
            requested_unit_code=request.requested_unit_code,
        )

    def _transfer(self, storage, request):
        """Execute an ordinary transfer inside the caller's atomic transaction."""
        if not isinstance(request, NativeLedgerTransferRequest):
            raise TypeError("request must be a NativeLedgerTransferRequest")

        if storage.operation_exists(request.operation_id):
            raise DuplicateOperationError("operation ID has already been used")

        sender_balance = storage.get_balance(request.sender)
        if sender_balance < request.amount_base_units:
            raise InsufficientBalanceError("sender has insufficient balance")

        recipient_balance = storage.get_balance(request.recipient)
        sender_after = sender_balance - request.amount_base_units
        recipient_after = recipient_balance + request.amount_base_units

        storage.insert_operation(request.operation_id, "TRANSFER")
        if (
            request.requested_value is None
            and request.requested_unit_code is None
        ):
            storage.insert_transfer(
                request.operation_id,
                request.sender,
                request.recipient,
                request.amount_base_units,
            )
        else:
            storage.insert_transfer(
                request.operation_id,
                request.sender,
                request.recipient,
                request.amount_base_units,
                request.requested_value,
                request.requested_unit_code,
            )
        storage.set_balance(request.sender, sender_after)
        storage.set_balance(request.recipient, recipient_after)

        return NativeLedgerTransferRecord(
            operation_id=request.operation_id,
            sender=request.sender,
            recipient=request.recipient,
            amount_base_units=request.amount_base_units,
            sender_balance_after=sender_after,
            recipient_balance_after=recipient_after,
            requested_value=request.requested_value,
            requested_unit_code=request.requested_unit_code,
        )

    def _compensate(self, storage, request):
        """Atomically reverse a transfer and its associated fee, if any."""
        if not isinstance(request, CompensationRequest):
            raise TypeError("request must be a CompensationRequest")

        if request.operation_id == request.original_operation_id:
            raise ValueError("compensation and original operation IDs must differ")

        if storage.operation_exists(request.operation_id):
            raise DuplicateOperationError("compensation operation ID has already been used")

        if storage.get_compensation_by_original(request.original_operation_id):
            raise DuplicateOperationError(
                "original operation has already been compensated"
            )

        original = self._read_transaction(
            storage, request.original_operation_id
        )
        if original is None:
            raise ValueError("original operation does not exist")
        if original.operation_type != "TRANSFER":
            raise ValueError("only transfer operations can be compensated")

        fee = original.fee_details
        amount = original.amount_base_units
        sender = original.sender
        recipient = original.recipient

        recipient_balance = storage.get_balance(recipient)
        if recipient_balance < amount:
            raise InsufficientBalanceError(
                "recipient has insufficient balance for compensation"
            )

        sender_credit = amount
        fee_recipient = None
        fee_drika = 0
        fee_base_units = 0
        fee_operation_type = None
        resource_units = 0
        fee_recipient_balance_after = None

        if fee is not None:
            fee_recipient = fee.fee_recipient
            fee_drika = fee.fee_drika
            fee_base_units = fee.fee_base_units
            fee_operation_type = fee.operation_type
            resource_units = fee.resource_units

            fee_balance = storage.get_balance(fee_recipient)
            if fee_balance < fee_base_units:
                raise InsufficientBalanceError(
                    "fee recipient has insufficient balance for compensation"
                )
            fee_recipient_balance_after = fee_balance - fee_base_units
            sender_credit += fee_base_units

        sender_balance_after = storage.get_balance(sender) + sender_credit
        recipient_balance_after = recipient_balance - amount

        # All checks precede writes. The enclosing engine transaction
        # makes the compensation record and balance changes atomic.
        storage.insert_compensation(
            request.operation_id,
            request.original_operation_id,
            request.reason,
        )
        storage.set_balance(sender, sender_balance_after)
        storage.set_balance(recipient, recipient_balance_after)

        if fee is not None:
            storage.set_balance(
                fee_recipient, fee_recipient_balance_after
            )

        return CompensationRecord(
            operation_id=request.operation_id,
            original_operation_id=request.original_operation_id,
            reason=request.reason,
            original_operation_type=original.operation_type,
            sender=sender,
            recipient=recipient,
            amount_base_units=amount,
            fee_recipient=fee_recipient,
            fee_drika=fee_drika,
            fee_base_units=fee_base_units,
            fee_operation_type=fee_operation_type,
            resource_units=resource_units,
            sender_balance_after=sender_balance_after,
            recipient_balance_after=recipient_balance_after,
            fee_recipient_balance_after=fee_recipient_balance_after,
        )

    def rebuild_balance_projection(self):
        """Atomically rebuild the mutable balance projection."""
        with self.transaction(immediate=True) as transaction:
            return transaction.rebuild_balance_projection()

    def transfer_with_fee(self, request):
        """Execute through the official transaction operation contract."""
        with self.transaction(immediate=True) as transaction:
            return transaction.transfer_with_fee(request)

    def _transfer_with_fee(self, storage, request):
        """Execute transfer and fee in the caller's atomic transaction."""
        if not isinstance(request, TransferWithFeeRequest):
            raise TypeError("request must be a TransferWithFeeRequest")
        if storage.operation_exists(request.operation_id):
            raise DuplicateOperationError(
                "operation ID has already been used"
            )

        sender_balance = storage.get_balance(request.sender)
        recipient_balance = storage.get_balance(request.recipient)
        fee_recipient_balance = storage.get_balance(
            request.fee_recipient
        )

        total_debit = (
            request.amount_base_units + request.fee_base_units
        )
        if sender_balance < total_debit:
            raise InsufficientBalanceError(
                "insufficient balance for transfer and fee"
            )

        new_balances = (
            (request.sender, sender_balance - total_debit),
            (
                request.recipient,
                recipient_balance + request.amount_base_units,
            ),
            (
                request.fee_recipient,
                fee_recipient_balance + request.fee_base_units,
            ),
        )

        storage.insert_operation(request.operation_id)

        for account, amount in new_balances:
            storage.set_balance(account, amount)

        storage.insert_transfer(
            request.operation_id,
            request.sender,
            request.recipient,
            request.amount_base_units,
        )

        storage.insert_fee_payment((
            request.operation_id,
            request.sender,
            request.recipient,
            request.fee_recipient,
            request.operation_type,
            request.resource_units,
            str(request.fee_drika),
            str(request.fee_base_units),
        ))

        return TransferWithFeeRecord(
            operation_id=request.operation_id,
            sender=request.sender,
            recipient=request.recipient,
            amount_base_units=request.amount_base_units,
            fee_recipient=request.fee_recipient,
            fee_drika=request.fee_drika,
            fee_base_units=request.fee_base_units,
            operation_type=request.operation_type,
            resource_units=request.resource_units,
            sender_balance_after=new_balances[0][1],
            recipient_balance_after=new_balances[1][1],
            fee_recipient_balance_after=new_balances[2][1],
        )

    def create_outbox_dispatcher(self, destination):
        """Create a dispatcher using this engine's transaction lifecycle."""
        from platform_core.native_ledger.outbox import OutboxDispatcher

        return OutboxDispatcher(self, destination)

    def close(self):
        """Dispose only engines created and owned by this instance."""
        if self._owns_engine:
            self._engine.dispose()
            self._owns_engine = False
