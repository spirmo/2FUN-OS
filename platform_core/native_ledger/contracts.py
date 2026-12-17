"""Backend-independent contracts for the OS-owned Native Ledger."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import ContextManager, Optional, Protocol


def _require_text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")


def _validate_optional_aware_timestamp(name: str, value: Optional[str]) -> None:
    if value is None:
        return
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{name} must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name} must include a timezone offset")


def _require_positive_decimal(name: str, value: Decimal) -> None:
    if not isinstance(value, Decimal):
        raise ValueError(f"{name} must be a Decimal")
    if not value.is_finite() or value <= 0:
        raise ValueError(f"{name} must be finite and positive")


def _require_positive_integer(name: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


def _require_non_negative_integer(name: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")


def _require_non_negative_decimal(name: str, value: Decimal) -> None:
    if not isinstance(value, Decimal):
        raise ValueError(f"{name} must be a Decimal")
    if not value.is_finite() or value < 0:
        raise ValueError(f"{name} must be finite and non-negative")


def _validate_requested_metadata(requested_value, requested_unit_code):
    if (requested_value is None) != (requested_unit_code is None):
        raise ValueError("requested value and unit code must be provided together")
    if requested_value is not None:
        _require_text("requested_value", requested_value)
        _require_text("requested_unit_code", requested_unit_code)


@dataclass(frozen=True)
class ActivityRecordRequest:
    """Backend-independent request to record a traceable activity."""

    transaction_id: str
    event_id: str
    user_id: str
    amount: Decimal
    currency: str
    transaction_type: str
    timestamp: str
    metadata_json: str

    def __post_init__(self):
        _require_text("transaction_id", self.transaction_id)
        _require_text("event_id", self.event_id)
        _require_text("user_id", self.user_id)
        _require_non_negative_decimal("amount", self.amount)
        _require_text("currency", self.currency)
        _require_text("transaction_type", self.transaction_type)
        _require_text("timestamp", self.timestamp)
        _require_text("metadata_json", self.metadata_json)


@dataclass(frozen=True)
class ActivityRecord:
    """Immutable persisted activity record."""

    transaction_id: str
    event_id: str
    user_id: str
    amount: Decimal
    currency: str
    transaction_type: str
    timestamp: str
    metadata_json: str

    def __post_init__(self):
        _require_text("transaction_id", self.transaction_id)
        _require_text("event_id", self.event_id)
        _require_text("user_id", self.user_id)
        _require_non_negative_decimal("amount", self.amount)
        _require_text("currency", self.currency)
        _require_text("transaction_type", self.transaction_type)
        _require_text("timestamp", self.timestamp)
        _require_text("metadata_json", self.metadata_json)


@dataclass(frozen=True)
class IssueRequest:
    """Request to issue an asset into a Drika-denominated ledger balance."""

    tx_id: str
    recipient: str
    amount_drika: Decimal

    def __post_init__(self):
        _require_text("tx_id", self.tx_id)
        _require_text("recipient", self.recipient)
        _require_positive_decimal("amount_drika", self.amount_drika)


@dataclass(frozen=True)
class IssuanceRecord:
    """Immutable record of an accepted issuance operation."""

    tx_id: str
    recipient: str
    amount_drika: Decimal

    def __post_init__(self):
        _require_text("tx_id", self.tx_id)
        _require_text("recipient", self.recipient)
        _require_positive_decimal("amount_drika", self.amount_drika)


@dataclass(frozen=True)
class TransferRequest:
    """Request to transfer value between ledger accounts."""

    tx_id: str
    sender: str
    recipient: str
    amount_drika: Decimal

    def __post_init__(self):
        _require_text("tx_id", self.tx_id)
        _require_text("sender", self.sender)
        _require_text("recipient", self.recipient)
        if self.sender == self.recipient:
            raise ValueError("sender and recipient must be different")
        _require_positive_decimal("amount_drika", self.amount_drika)


@dataclass(frozen=True)
class TransferRecord:
    """Immutable record of an accepted transfer operation."""

    tx_id: str
    sender: str
    recipient: str
    amount_drika: Decimal

    def __post_init__(self):
        _require_text("tx_id", self.tx_id)
        _require_text("sender", self.sender)
        _require_text("recipient", self.recipient)
        if self.sender == self.recipient:
            raise ValueError("sender and recipient must be different")
        _require_positive_decimal("amount_drika", self.amount_drika)


@dataclass(frozen=True)
class FeePaymentRequest:
    """Request to record a fee payment in Drika."""

    tx_id: str
    payer: str
    transfer_recipient: str
    fee_recipient: str
    operation_type: str
    resource_units: int
    fee_drika: Decimal

    def __post_init__(self):
        _require_text("tx_id", self.tx_id)
        _require_text("payer", self.payer)
        _require_text("transfer_recipient", self.transfer_recipient)
        _require_text("fee_recipient", self.fee_recipient)
        _require_text("operation_type", self.operation_type)
        _require_positive_integer("resource_units", self.resource_units)
        _require_positive_decimal("fee_drika", self.fee_drika)


@dataclass(frozen=True)
class FeePaymentRecord:
    """Immutable record of an accepted fee payment."""

    tx_id: str
    payer: str
    transfer_recipient: str
    fee_recipient: str
    operation_type: str
    resource_units: int
    fee_drika: Decimal

    def __post_init__(self):
        _require_text("tx_id", self.tx_id)
        _require_text("payer", self.payer)
        _require_text("transfer_recipient", self.transfer_recipient)
        _require_text("fee_recipient", self.fee_recipient)
        _require_text("operation_type", self.operation_type)
        _require_positive_integer("resource_units", self.resource_units)
        _require_positive_decimal("fee_drika", self.fee_drika)


@dataclass(frozen=True)
class TransferWithFeeRequest:
    """Atomic transfer and fee request using exact scaled integer base units representing Drika."""

    operation_id: str
    sender: str
    recipient: str
    amount_base_units: int
    fee_recipient: str
    fee_drika: int
    fee_base_units: int
    operation_type: str
    resource_units: int

    def __post_init__(self):
        _require_text("operation_id", self.operation_id)
        _require_text("sender", self.sender)
        _require_text("recipient", self.recipient)
        _require_text("fee_recipient", self.fee_recipient)
        _require_text("operation_type", self.operation_type)

        if self.sender == self.recipient:
            raise ValueError("sender and recipient must be different")
        if self.fee_recipient in (self.sender, self.recipient):
            raise ValueError("fee_recipient must differ from sender and recipient")

        _require_positive_integer("amount_base_units", self.amount_base_units)
        _require_non_negative_integer("fee_drika", self.fee_drika)
        _require_non_negative_integer("fee_base_units", self.fee_base_units)
        _require_non_negative_integer("resource_units", self.resource_units)


@dataclass(frozen=True)
class NativeLedgerTransferRequest:
    """Ordinary transfer request denominated in Drika, represented internally as exact scaled integer base units."""

    operation_id: str
    sender: str
    recipient: str
    amount_base_units: int
    requested_value: Optional[str] = None
    requested_unit_code: Optional[str] = None

    def __post_init__(self):
        _require_text("operation_id", self.operation_id)
        _validate_requested_metadata(self.requested_value, self.requested_unit_code)
        _require_text("sender", self.sender)
        _require_text("recipient", self.recipient)
        if self.sender == self.recipient:
            raise ValueError("sender and recipient must be different")
        _require_positive_integer("amount_base_units", self.amount_base_units)


@dataclass(frozen=True)
class NativeLedgerTransferRecord:
    """Immutable result of an ordinary Native Ledger transfer."""

    operation_id: str
    sender: str
    recipient: str
    amount_base_units: int
    sender_balance_after: int
    recipient_balance_after: int
    requested_value: Optional[str] = None
    requested_unit_code: Optional[str] = None

    def __post_init__(self):
        _require_text("operation_id", self.operation_id)
        _validate_requested_metadata(self.requested_value, self.requested_unit_code)
        _require_text("sender", self.sender)
        _require_text("recipient", self.recipient)
        if self.sender == self.recipient:
            raise ValueError("sender and recipient must be different")
        _require_positive_integer("amount_base_units", self.amount_base_units)
        _require_non_negative_integer("sender_balance_after", self.sender_balance_after)
        _require_non_negative_integer("recipient_balance_after", self.recipient_balance_after)


@dataclass(frozen=True)
class NativeLedgerIssueRequest:
    """Issuance request denominated in Drika, represented internally as exact scaled integer base units."""

    operation_id: str
    recipient: str
    amount_base_units: int
    requested_value: Optional[str] = None
    requested_unit_code: Optional[str] = None

    def __post_init__(self):
        _require_text("operation_id", self.operation_id)
        _validate_requested_metadata(self.requested_value, self.requested_unit_code)
        _require_text("recipient", self.recipient)
        _require_positive_integer("amount_base_units", self.amount_base_units)


@dataclass(frozen=True)
class NativeLedgerIssuanceRecord:
    """Immutable result of a Native Ledger issuance."""

    operation_id: str
    recipient: str
    amount_base_units: int
    balance_after: int
    requested_value: Optional[str] = None
    requested_unit_code: Optional[str] = None

    def __post_init__(self):
        _require_text("operation_id", self.operation_id)
        _validate_requested_metadata(self.requested_value, self.requested_unit_code)
        _require_text("recipient", self.recipient)
        _require_positive_integer("amount_base_units", self.amount_base_units)
        _require_non_negative_integer("balance_after", self.balance_after)


@dataclass(frozen=True)
class CompensationRequest:
    """Request to compensate one previously committed transfer."""

    operation_id: str
    original_operation_id: str
    reason: str

    def __post_init__(self):
        _require_text("operation_id", self.operation_id)
        _require_text("original_operation_id", self.original_operation_id)
        _require_text("reason", self.reason)
        if self.operation_id == self.original_operation_id:
            raise ValueError("compensation and original operation IDs must differ")


@dataclass(frozen=True)
class CompensationRecord:
    """Immutable result containing the original transfer and compensation state."""

    operation_id: str
    original_operation_id: str
    reason: str
    original_operation_type: str
    sender: str
    recipient: str
    amount_base_units: int
    fee_recipient: Optional[str]
    fee_drika: int
    fee_base_units: int
    fee_operation_type: Optional[str]
    resource_units: int
    sender_balance_after: int
    recipient_balance_after: int
    fee_recipient_balance_after: Optional[int]

    def __post_init__(self):
        _require_text("operation_id", self.operation_id)
        _require_text("original_operation_id", self.original_operation_id)
        _require_text("reason", self.reason)
        _require_text("original_operation_type", self.original_operation_type)
        _require_text("sender", self.sender)
        _require_text("recipient", self.recipient)

        if self.operation_id == self.original_operation_id:
            raise ValueError("compensation and original operation IDs must differ")
        if self.sender == self.recipient:
            raise ValueError("sender and recipient must be different")

        _require_positive_integer("amount_base_units", self.amount_base_units)
        _require_non_negative_integer("fee_drika", self.fee_drika)
        _require_non_negative_integer("fee_base_units", self.fee_base_units)
        _require_non_negative_integer("resource_units", self.resource_units)
        _require_non_negative_integer("sender_balance_after", self.sender_balance_after)
        _require_non_negative_integer("recipient_balance_after", self.recipient_balance_after)

        if self.fee_recipient is None:
            if self.fee_operation_type is not None:
                raise ValueError("fee_operation_type requires fee_recipient")
            if self.fee_recipient_balance_after is not None:
                raise ValueError("fee balance requires fee_recipient")
            if self.fee_drika != 0 or self.fee_base_units != 0 or self.resource_units != 0:
                raise ValueError("fee values must be zero without a fee recipient")
        else:
            _require_text("fee_recipient", self.fee_recipient)
            _require_text("fee_operation_type", self.fee_operation_type)
            if self.fee_recipient in (self.sender, self.recipient):
                raise ValueError("fee_recipient must differ from sender and recipient")
            if self.fee_recipient_balance_after is None:
                raise ValueError("fee recipient balance is required")
            _require_non_negative_integer(
                "fee_recipient_balance_after",
                self.fee_recipient_balance_after,
            )


class LedgerTransaction(Protocol):
    """Opaque transaction handle independent of storage technology."""

    def record_activity(
        self, request: ActivityRecordRequest
    ) -> ActivityRecord:
        ...

    def get_activity_record(
        self, transaction_id: str
    ) -> Optional[ActivityRecord]:
        ...

    def list_activity_records(
        self, user_id: str
    ) -> tuple[ActivityRecord, ...]:
        ...

    def issue(
        self, request: NativeLedgerIssueRequest
    ) -> NativeLedgerIssuanceRecord:
        ...

    def get_balance(self, account: str) -> int:
        ...

    def get_transaction(
        self, operation_id: str
    ) -> Optional["NativeLedgerTransactionRecord"]:
        ...

    def transfer(
        self, request: NativeLedgerTransferRequest
    ) -> NativeLedgerTransferRecord:
        ...

    def transfer_with_fee(
        self, request: TransferWithFeeRequest
    ) -> "TransferWithFeeRecord":
        ...

    def compensate(
        self, request: CompensationRequest
    ) -> CompensationRecord:
        ...

    def enlist(self, participant: "TransactionParticipant") -> None:
        ...


class NativeLedgerEngine(Protocol):
    """Backend-independent Native Ledger transaction boundary."""

    def transaction(self) -> ContextManager[LedgerTransaction]:
        """Begin a transaction managed by the Native Ledger."""
        ...


class NativeLedgerOperationError(ValueError):
    """Base error for Native Ledger operation failures."""


class DuplicateOperationError(NativeLedgerOperationError):
    """Raised when an operation ID has already been used."""


class InsufficientBalanceError(NativeLedgerOperationError):
    """Raised when an account cannot cover an operation's debit."""


@dataclass(frozen=True)
class TransferWithFeeRecord:
    """Immutable result of one atomic transfer-and-fee operation."""

    operation_id: str
    sender: str
    recipient: str
    amount_base_units: int
    fee_recipient: str
    fee_drika: int
    fee_base_units: int
    operation_type: str
    resource_units: int
    sender_balance_after: int
    recipient_balance_after: int
    fee_recipient_balance_after: int

    def __post_init__(self):
        _require_text("operation_id", self.operation_id)
        _require_text("sender", self.sender)
        _require_text("recipient", self.recipient)
        _require_text("fee_recipient", self.fee_recipient)
        _require_text("operation_type", self.operation_type)

        if self.sender == self.recipient:
            raise ValueError("sender and recipient must be different")
        if self.fee_recipient in (self.sender, self.recipient):
            raise ValueError(
                "fee_recipient must differ from sender and recipient"
            )

        _require_positive_integer(
            "amount_base_units", self.amount_base_units
        )
        _require_non_negative_integer("fee_drika", self.fee_drika)
        _require_non_negative_integer("fee_base_units", self.fee_base_units)
        _require_non_negative_integer("resource_units", self.resource_units)
        _require_non_negative_integer("sender_balance_after", self.sender_balance_after)
        _require_non_negative_integer("recipient_balance_after", self.recipient_balance_after)
        _require_non_negative_integer("fee_recipient_balance_after", self.fee_recipient_balance_after)


class TransactionParticipant(Protocol):
    """A trusted operation that participates in the enclosing ledger transaction."""

    participant_id: str

    def execute(self, transaction: LedgerTransaction) -> None:
        """Execute work within the active Native Ledger transaction."""
        ...


@dataclass(frozen=True)
class NativeLedgerFeeDetails:
    """Immutable fee details associated with a transfer operation."""

    fee_recipient: str
    fee_drika: int
    fee_base_units: int
    operation_type: str
    resource_units: int

    def __post_init__(self):
        _require_text("fee_recipient", self.fee_recipient)
        _require_text("operation_type", self.operation_type)
        _require_non_negative_integer("fee_drika", self.fee_drika)
        _require_non_negative_integer("fee_base_units", self.fee_base_units)
        _require_non_negative_integer("resource_units", self.resource_units)


@dataclass(frozen=True)
class NativeLedgerTransactionRecord:
    """Unified immutable view of a transfer or issuance operation."""

    operation_id: str
    operation_type: str
    recipient: str
    amount_base_units: int
    sender: Optional[str] = None
    fee_details: Optional[NativeLedgerFeeDetails] = None
    requested_value: Optional[str] = None
    requested_unit_code: Optional[str] = None
    pricing_decision_at: Optional[str] = None
    price_valid_from: Optional[str] = None
    price_valid_until: Optional[str] = None
    executed_at: Optional[str] = None

    def __post_init__(self):
        _require_text("operation_id", self.operation_id)
        _validate_requested_metadata(self.requested_value, self.requested_unit_code)

        for name in (
            "pricing_decision_at",
            "price_valid_from",
            "price_valid_until",
            "executed_at",
        ):
            _validate_optional_aware_timestamp(name, getattr(self, name))

        if (
            self.price_valid_from is not None
            and self.price_valid_until is not None
            and datetime.fromisoformat(self.price_valid_from.replace("Z", "+00:00"))
            > datetime.fromisoformat(self.price_valid_until.replace("Z", "+00:00"))
        ):
            raise ValueError("price_valid_from must not be after price_valid_until")

        _require_text("operation_type", self.operation_type)
        _require_text("recipient", self.recipient)
        _require_positive_integer("amount_base_units", self.amount_base_units)

        if self.operation_type == "TRANSFER":
            _require_text("sender", self.sender)
            if self.sender == self.recipient:
                raise ValueError("sender and recipient must be different")
            if self.fee_details is not None and not isinstance(
                self.fee_details, NativeLedgerFeeDetails
            ):
                raise ValueError("fee_details must be NativeLedgerFeeDetails")

        elif self.operation_type == "ISSUANCE":
            if self.sender is not None:
                raise ValueError("issuance sender must be None")
            if self.fee_details is not None:
                raise ValueError("issuance cannot contain fee details")
        else:
            raise ValueError("unsupported ledger operation_type")
