"""Persistent Outbox dispatch contracts for the OS-owned Native Ledger."""

from enum import Enum
from typing import Any, Mapping, Protocol
import json


class DestinationStatus(str, Enum):
    COMPLETED = "COMPLETED"
    NOT_FOUND = "NOT_FOUND"
    UNKNOWN = "UNKNOWN"


class OutboxDispatchStatus(str, Enum):
    COMPLETED = "COMPLETED"
    PROCESSING = "PROCESSING"
    FAILED = "FAILED"
    NOT_FOUND = "NOT_FOUND"


class DestinationDeliveryRejected(Exception):
    """The destination definitively rejected the delivery."""


class DestinationDeliveryUnknown(Exception):
    """The delivery outcome is unknown and must be reconciled."""


class OutboxDestination(Protocol):
    """External destination with idempotent delivery and status lookup."""

    name: str

    def deliver(
        self,
        *,
        idempotency_key: str,
        payload: Mapping[str, Any],
    ) -> None:
        """Deliver once logically; repeated keys must not duplicate effects."""
        ...

    def get_status(
        self,
        *,
        idempotency_key: str,
    ) -> DestinationStatus:
        """Return authoritative destination status for the given key."""
        ...


class OutboxDispatcher:
    """Dispatch one persisted Outbox record through a trusted destination."""

    def __init__(self, engine, destination: OutboxDestination):
        if not callable(getattr(engine, "transaction", None)):
            raise TypeError("engine must provide transaction()")

        if not isinstance(getattr(destination, "name", None), str):
            raise TypeError("destination must provide a name")

        if not destination.name.strip():
            raise ValueError("destination name must not be empty")

        if not callable(getattr(destination, "deliver", None)):
            raise TypeError("destination must provide deliver()")

        if not callable(getattr(destination, "get_status", None)):
            raise TypeError("destination must provide get_status()")

        self._engine = engine
        self._destination = destination

    @staticmethod
    def _validate_tracking_id(tracking_id):
        if not isinstance(tracking_id, str) or not tracking_id.strip():
            raise ValueError("tracking_id must be a non-empty string")

    @staticmethod
    def _decode_payload(payload_json):
        try:
            payload = json.loads(payload_json)
        except (TypeError, ValueError) as exc:
            raise ValueError("Outbox payload is invalid JSON") from exc

        if not isinstance(payload, dict):
            raise ValueError("Outbox payload must be a JSON object")

        return payload

    @staticmethod
    def _timestamp():
        from datetime import datetime, timezone
        return datetime.now(timezone.utc).isoformat()

    def _read_record(self, tracking_id):
        with self._engine.transaction() as transaction:
            return transaction.get_outbox_record(tracking_id)

    def _transition(
        self, tracking_id, expected, new, last_error=None, lease_owner=None
    ):
        with self._engine.transaction(immediate=True) as transaction:
            transaction.transition_outbox(
                tracking_id, expected, new, self._timestamp(),
                last_error, lease_owner,
            )

    def recover_pending(self, *, worker_id, limit=100, lease_seconds=60):
        """Claim recoverable records and reconcile them through dispatch()."""
        from datetime import datetime, timedelta, timezone
        import uuid

        if not isinstance(worker_id, str) or not worker_id.strip():
            raise ValueError("worker_id must be a non-empty string")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        if (
            isinstance(lease_seconds, bool)
            or not isinstance(lease_seconds, (int, float))
            or lease_seconds <= 0
        ):
            raise ValueError("lease_seconds must be positive")

        now = datetime.now(timezone.utc).isoformat()
        with self._engine.transaction() as transaction:
            candidates = transaction.list_recoverable_outbox(now, limit)

        results = []
        for candidate in candidates:
            claim_time = datetime.now(timezone.utc)
            claim_now = claim_time.isoformat()
            expires = (
                claim_time + timedelta(seconds=lease_seconds)
            ).isoformat()

            with self._engine.transaction(immediate=True) as transaction:
                claim_owner = f"{worker_id}:{uuid.uuid4().hex}"
                claimed = transaction.claim_outbox(
                    candidate["tracking_id"],
                    claim_owner,
                    claim_now,
                    expires,
                )

            if not claimed:
                continue

            result = self.dispatch(
                candidate["tracking_id"], lease_owner=claim_owner
            )
            results.append((candidate["tracking_id"], result))

        return tuple(results)

    def dispatch(self, tracking_id, *, lease_owner=None):
        """Dispatch a PENDING record or reconcile a previous PROCESSING record."""
        self._validate_tracking_id(tracking_id)

        record = self._read_record(tracking_id)
        if record is None:
            return OutboxDispatchStatus.NOT_FOUND

        if record["destination"] != self._destination.name:
            raise ValueError("Outbox destination does not match dispatcher")

        status = record["status"]

        if status == "COMPLETED":
            return OutboxDispatchStatus.COMPLETED

        if status == "FAILED":
            self._transition(tracking_id, "FAILED", "PENDING", lease_owner=lease_owner)
            status = "PENDING"

        if status == "PENDING":
            self._transition(tracking_id, "PENDING", "PROCESSING", lease_owner=lease_owner)
            record = self._read_record(tracking_id)
            if record is None:
                raise RuntimeError("Outbox record disappeared after claim")
            status = record["status"]

        if status != "PROCESSING":
            raise ValueError("Unsupported Outbox state")

        idempotency_key = record["operation_id"]

        destination_status = self._destination.get_status(
            idempotency_key=idempotency_key,
        )

        if destination_status == DestinationStatus.COMPLETED:
            self._transition(tracking_id, "PROCESSING", "COMPLETED", lease_owner=lease_owner)
            return OutboxDispatchStatus.COMPLETED

        if destination_status == DestinationStatus.UNKNOWN:
            return OutboxDispatchStatus.PROCESSING

        if destination_status != DestinationStatus.NOT_FOUND:
            raise ValueError("Destination returned an invalid status")

        payload = self._decode_payload(record["payload_json"])

        # A destination must guarantee authoritative NOT_FOUND and
        # idempotent handling of repeated idempotency keys.
        try:
            self._destination.deliver(
                idempotency_key=idempotency_key,
                payload=payload,
            )
        except DestinationDeliveryRejected as exc:
            self._transition(
                tracking_id,
                "PROCESSING",
                "FAILED",
                str(exc) or "Destination rejected delivery",
                lease_owner=lease_owner,
            )
            return OutboxDispatchStatus.FAILED
        except DestinationDeliveryUnknown:
            return OutboxDispatchStatus.PROCESSING

        confirmed_status = self._destination.get_status(
            idempotency_key=idempotency_key,
        )

        if confirmed_status == DestinationStatus.COMPLETED:
            self._transition(tracking_id, "PROCESSING", "COMPLETED", lease_owner=lease_owner)
            return OutboxDispatchStatus.COMPLETED

        # Do not mark the record FAILED or retry blindly when the result
        # cannot be authoritatively confirmed.
        return OutboxDispatchStatus.PROCESSING
