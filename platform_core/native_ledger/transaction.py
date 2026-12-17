"""Backend-independent transaction lifecycle and participant coordination."""

from contextlib import contextmanager
from .contracts import (
    ActivityRecordRequest, ActivityRecord,
    CompensationRequest, CompensationRecord,
)


class LedgerTransaction:
    """Opaque transaction handle with a controlled lifecycle."""

    def __init__(
        self,
        operation_handler=None,
        read_handler=None,
        transaction_read_handler=None,
        transfer_with_fee_handler=None,
        transfer_handler=None,
        release_issuance_read_handler=None,
        release_stage_read_handler=None,
        release_stage_totals_handler=None,
        release_issuance_write_handler=None,
        release_stage_write_handler=None,
        ledger_state_read_handler=None,
        balance_projection_rebuild_handler=None,
        balance_delete_handler=None,
        ledger_meta_write_handler=None,
        operation_insert_handler=None,
        transfer_insert_handler=None,
        issuance_insert_handler=None,
        balance_write_handler=None,
        fee_payment_insert_handler=None,
        activity_record_write_handler=None,
        activity_record_read_handler=None,
        activity_records_by_user_handler=None,
        compensation_handler=None,
        idempotency_read_handler=None,
        idempotency_write_handler=None,
        outbox_read_handler=None,
        outbox_write_handler=None,
        outbox_transition_handler=None,
        outbox_list_recoverable_handler=None,
        outbox_claim_handler=None,
    ):
        self._operation_handler = operation_handler
        self._read_handler = read_handler
        self._transaction_read_handler = transaction_read_handler
        self._transfer_with_fee_handler = transfer_with_fee_handler
        self._transfer_handler = transfer_handler
        self._release_issuance_read_handler = release_issuance_read_handler
        self._release_stage_read_handler = release_stage_read_handler
        self._release_stage_totals_handler = release_stage_totals_handler
        self._release_issuance_write_handler = release_issuance_write_handler
        self._release_stage_write_handler = release_stage_write_handler
        self._ledger_state_read_handler = ledger_state_read_handler
        self._balance_projection_rebuild_handler = balance_projection_rebuild_handler
        self._balance_delete_handler = balance_delete_handler
        self._ledger_meta_write_handler = ledger_meta_write_handler
        self._operation_insert_handler = operation_insert_handler
        self._transfer_insert_handler = transfer_insert_handler
        self._issuance_insert_handler = issuance_insert_handler
        self._balance_write_handler = balance_write_handler
        self._fee_payment_insert_handler = fee_payment_insert_handler
        self._activity_record_write_handler = activity_record_write_handler
        self._activity_record_read_handler = activity_record_read_handler
        self._activity_records_by_user_handler = activity_records_by_user_handler
        self._compensation_handler = compensation_handler

        self._idempotency_read_handler = idempotency_read_handler
        self._idempotency_write_handler = idempotency_write_handler
        self._outbox_read_handler = outbox_read_handler
        self._outbox_write_handler = outbox_write_handler
        self._outbox_transition_handler = outbox_transition_handler
        self._outbox_list_recoverable_handler = outbox_list_recoverable_handler
        self._outbox_claim_handler = outbox_claim_handler
        self._active = True
        self._participants = []
        self._participant_ids = set()
        self._participants_executed = False

    @property
    def is_active(self):
        return self._active

    def _require_active(self):
        if not self._active:
            raise RuntimeError("ledger transaction is no longer active")

    def issue(self, request):
        self._require_active()
        if not callable(self._operation_handler):
            raise RuntimeError("ledger issue operation is unavailable")
        return self._operation_handler(request)

    def transfer(self, request):
        self._require_active()
        if not callable(self._transfer_handler):
            raise RuntimeError("ledger transfer operation is unavailable")
        return self._transfer_handler(request)

    def transfer_with_fee(self, request):
        self._require_active()
        if not callable(self._transfer_with_fee_handler):
            raise RuntimeError("ledger transfer-with-fee operation is unavailable")
        return self._transfer_with_fee_handler(request)

    def compensate(self, request):
        self._require_active()
        if not isinstance(request, CompensationRequest):
            raise TypeError("request must be a CompensationRequest")
        if not callable(self._compensation_handler):
            raise RuntimeError("compensation operation is unavailable")
        result = self._compensation_handler(request)
        if not isinstance(result, CompensationRecord):
            raise TypeError("compensation handler must return a CompensationRecord")
        return result

    def record_activity(self, request):
        self._require_active()
        if not isinstance(request, ActivityRecordRequest):
            raise TypeError("request must be an ActivityRecordRequest")
        if not callable(self._activity_record_write_handler):
            raise RuntimeError("activity record insertion is unavailable")
        result = self._activity_record_write_handler(request)
        if not isinstance(result, ActivityRecord):
            raise TypeError("activity record handler must return an ActivityRecord")
        return result

    def get_activity_record(self, transaction_id):
        self._require_active()
        if not isinstance(transaction_id, str) or not transaction_id.strip():
            raise ValueError("transaction_id must be a non-empty string")
        if not callable(self._activity_record_read_handler):
            raise RuntimeError("activity record read is unavailable")
        return self._activity_record_read_handler(transaction_id)

    def list_activity_records(self, user_id):
        self._require_active()
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id must be a non-empty string")
        if not callable(self._activity_records_by_user_handler):
            raise RuntimeError("activity records list is unavailable")
        return tuple(self._activity_records_by_user_handler(user_id))

    def get_balance(self, account):
        self._require_active()
        if not isinstance(account, str) or not account.strip():
            raise ValueError("account must be a non-empty string")
        if not callable(self._read_handler):
            raise RuntimeError("ledger balance read is unavailable")
        return self._read_handler(account)

    def get_transaction(self, operation_id):
        self._require_active()
        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError("operation_id must be a non-empty string")
        if not callable(self._transaction_read_handler):
            raise RuntimeError("ledger transaction read is unavailable")
        return self._transaction_read_handler(operation_id)

    def rebuild_balance_projection(self):
        self._require_active()
        if not callable(self._balance_projection_rebuild_handler):
            raise RuntimeError("balance projection rebuild is unavailable")
        return self._balance_projection_rebuild_handler()

    def load_ledger_state(self):
        self._require_active()
        if not callable(self._ledger_state_read_handler):
            raise RuntimeError("persistent ledger state read is unavailable")
        return self._ledger_state_read_handler()

    def get_release_issuance(self, tx_id):
        self._require_active()
        if not isinstance(tx_id, str) or not tx_id.strip():
            raise ValueError("tx_id must be a non-empty string")
        if not callable(self._release_issuance_read_handler):
            raise RuntimeError("release issuance read is unavailable")
        return self._release_issuance_read_handler(tx_id)

    def get_release_stage_state(self, stage_number):
        self._require_active()
        if isinstance(stage_number, bool) or not isinstance(stage_number, int):
            raise ValueError("stage_number must be an integer")
        if not callable(self._release_stage_read_handler):
            raise RuntimeError("release stage read is unavailable")
        return self._release_stage_read_handler(stage_number)

    def get_release_stage_totals(self):
        self._require_active()
        if not callable(self._release_stage_totals_handler):
            raise RuntimeError("release stage totals read is unavailable")
        return self._release_stage_totals_handler()

    def record_release_issuance(
        self, tx_id, stage_number, amount, recorded_at
    ):
        self._require_active()
        if not callable(self._release_issuance_write_handler):
            raise RuntimeError("release issuance write is unavailable")
        self._release_issuance_write_handler(
            tx_id, stage_number, amount, recorded_at
        )

    def set_release_stage_issued_amount(self, stage_number, amount):
        self._require_active()
        if not callable(self._release_stage_write_handler):
            raise RuntimeError("release stage write is unavailable")
        self._release_stage_write_handler(stage_number, amount)

    def insert_operation(self, operation_id, operation_type='TRANSFER'):
        self._require_active()
        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError('operation_id must be a non-empty string')
        if not isinstance(operation_type, str) or not operation_type.strip():
            raise ValueError('operation_type must be a non-empty string')
        if not callable(self._operation_insert_handler):
            raise RuntimeError('ledger operation insertion is unavailable')
        self._operation_insert_handler(operation_id, operation_type)

    def insert_transfer(
        self, operation_id, sender, recipient, amount,
        requested_value=None, requested_unit_code=None,
        pricing_decision_at=None, price_valid_from=None,
        price_valid_until=None, executed_at=None,
    ):
        self._require_active()
        for name, value in (('operation_id', operation_id), ('sender', sender), ('recipient', recipient)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'{name} must be a non-empty string')
        if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
            raise ValueError('amount must be a positive integer')
        if not callable(self._transfer_insert_handler):
            raise RuntimeError('ledger transfer insertion is unavailable')
        self._transfer_insert_handler(
            operation_id, sender, recipient, amount,
            requested_value, requested_unit_code,
            pricing_decision_at, price_valid_from,
            price_valid_until, executed_at,
        )

    def insert_issuance(
        self, tx_id, recipient, amount,
        requested_value=None, requested_unit_code=None,
        pricing_decision_at=None, price_valid_from=None,
        price_valid_until=None, executed_at=None,
    ):
        self._require_active()
        for name, value in (('tx_id', tx_id), ('recipient', recipient)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'{name} must be a non-empty string')
        if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
            raise ValueError('amount must be a positive integer')
        if not callable(self._issuance_insert_handler):
            raise RuntimeError('ledger issuance insertion is unavailable')
        self._issuance_insert_handler(
            tx_id, recipient, amount,
            requested_value, requested_unit_code,
            pricing_decision_at, price_valid_from,
            price_valid_until, executed_at,
        )

    def set_balance(self, account, amount):
        self._require_active()
        if not isinstance(account, str) or not account.strip():
            raise ValueError('account must be a non-empty string')
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            raise ValueError('balance must be a non-negative integer')
        if not callable(self._balance_write_handler):
            raise RuntimeError('ledger balance write is unavailable')
        self._balance_write_handler(account, amount)

    def insert_fee_payment(self, values):
        self._require_active()
        if not isinstance(values, (tuple, list)) or len(values) != 8:
            raise ValueError('fee payment must contain exactly eight values')
        if not callable(self._fee_payment_insert_handler):
            raise RuntimeError('ledger fee payment insertion is unavailable')
        self._fee_payment_insert_handler(tuple(values))

    def delete_balance(self, account):
        self._require_active()
        if not isinstance(account, str) or not account.strip():
            raise ValueError("account must be a non-empty string")
        if not callable(self._balance_delete_handler):
            raise RuntimeError("ledger balance deletion is unavailable")
        self._balance_delete_handler(account)

    def set_ledger_meta(self, key, value):
        self._require_active()
        if not isinstance(key, str) or not key.strip():
            raise ValueError("metadata key must be a non-empty string")
        if not isinstance(value, str):
            raise TypeError("metadata value must be a string")
        if not callable(self._ledger_meta_write_handler):
            raise RuntimeError("ledger metadata write is unavailable")
        self._ledger_meta_write_handler(key, value)

    def get_idempotency_record(self, operation_id):
        self._require_active()
        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError("operation_id must be a non-empty string")
        if not callable(self._idempotency_read_handler):
            raise RuntimeError("idempotency read is unavailable")
        return self._idempotency_read_handler(operation_id)

    def insert_idempotency_record(
        self, operation_id, request_hash, result_json, created_at
    ):
        self._require_active()
        if not callable(self._idempotency_write_handler):
            raise RuntimeError("idempotency write is unavailable")
        self._idempotency_write_handler(
            operation_id, request_hash, result_json, created_at
        )

    def get_outbox_record(self, tracking_id):
        self._require_active()
        if not isinstance(tracking_id, str) or not tracking_id.strip():
            raise ValueError("tracking_id must be a non-empty string")
        if not callable(self._outbox_read_handler):
            raise RuntimeError("outbox read is unavailable")
        return self._outbox_read_handler(tracking_id)

    def insert_outbox_record(
        self, tracking_id, operation_id, destination, payload_json, created_at
    ):
        self._require_active()
        if not callable(self._outbox_write_handler):
            raise RuntimeError("outbox write is unavailable")
        self._outbox_write_handler(
            tracking_id, operation_id, destination, payload_json, created_at
        )

    def transition_outbox(
        self, tracking_id, expected_status, new_status,
        updated_at, last_error=None, lease_owner=None
    ):
        self._require_active()
        if not callable(self._outbox_transition_handler):
            raise RuntimeError("outbox transition is unavailable")
        self._outbox_transition_handler(
            tracking_id, expected_status, new_status,
            updated_at, last_error, lease_owner
        )

    def list_recoverable_outbox(self, now, limit=100):
        self._require_active()
        if not isinstance(now, str) or not now.strip():
            raise ValueError("now must be a non-empty string")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        if not callable(self._outbox_list_recoverable_handler):
            raise RuntimeError("outbox recovery listing is unavailable")
        return tuple(self._outbox_list_recoverable_handler(now, limit))

    def claim_outbox(self, tracking_id, lease_owner, now, lease_expires_at):
        self._require_active()
        for name, value in (
            ("tracking_id", tracking_id),
            ("lease_owner", lease_owner),
            ("now", now),
            ("lease_expires_at", lease_expires_at),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if not callable(self._outbox_claim_handler):
            raise RuntimeError("outbox claim is unavailable")
        return bool(self._outbox_claim_handler(
            tracking_id, lease_owner, now, lease_expires_at
        ))

    def enlist(self, participant):
        self._require_active()

        participant_id = getattr(participant, "participant_id", None)
        execute = getattr(participant, "execute", None)

        if not isinstance(participant_id, str) or not participant_id.strip():
            raise TypeError("participant must have a non-empty participant_id")

        if not callable(execute):
            raise TypeError("participant must provide execute(transaction)")

        if self._participants_executed:
            raise RuntimeError("participant execution has already started")

        if participant_id in self._participant_ids:
            raise ValueError("participant ID has already been enlisted")

        self._participant_ids.add(participant_id)
        self._participants.append(participant)

    def _execute_participants(self):
        self._require_active()

        if self._participants_executed:
            raise RuntimeError("participants have already been executed")

        self._participants_executed = True

        for participant in self._participants:
            participant.execute(self)

    def close(self):
        self._active = False
        self._operation_handler = None
        self._read_handler = None
        self._transaction_read_handler = None
        self._transfer_with_fee_handler = None
        self._transfer_handler = None
        self._release_issuance_read_handler = None
        self._release_stage_read_handler = None
        self._release_stage_totals_handler = None
        self._release_issuance_write_handler = None
        self._release_stage_write_handler = None
        self._ledger_state_read_handler = None
        self._balance_projection_rebuild_handler = None
        self._balance_delete_handler = None
        self._ledger_meta_write_handler = None
        self._operation_insert_handler = None
        self._transfer_insert_handler = None
        self._issuance_insert_handler = None
        self._balance_write_handler = None
        self._fee_payment_insert_handler = None
        self._activity_record_write_handler = None
        self._activity_record_read_handler = None
        self._activity_records_by_user_handler = None
        self._outbox_list_recoverable_handler = None
        self._outbox_claim_handler = None
        self._participants.clear()
        self._participant_ids.clear()


@contextmanager
def managed_transaction(engine, immediate=True):
    """Run work inside a transaction owned by the Native Ledger engine."""
    with engine.transaction(immediate=immediate) as transaction:
        yield transaction
