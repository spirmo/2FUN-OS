import unittest

from sqlalchemy import create_engine, text

from platform_core.native_ledger.storage import SQLiteStorageBackend
from platform_core.native_ledger.engine import NativeLedgerEngine
from platform_core.native_ledger.outbox import (
    DestinationStatus,
    DestinationDeliveryRejected,
    DestinationDeliveryUnknown,
    OutboxDispatchStatus,
)


class NativeLedgerOutboxTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        self.backend = SQLiteStorageBackend(self.engine)
        self.native_engine = NativeLedgerEngine(self.engine)

        with self.engine.begin() as connection:
            connection.execute(text("""
                CREATE TABLE ledger_operations (
                    tx_id TEXT PRIMARY KEY,
                    operation_type TEXT
                )
            """))
            connection.execute(text("""
                CREATE TABLE ledger_idempotency (
                    operation_id TEXT PRIMARY KEY,
                    request_hash TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """))
            connection.execute(text("""
                CREATE TABLE ledger_outbox (
                    tracking_id TEXT PRIMARY KEY,
                    operation_id TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (
                        status IN (
                            'PENDING', 'PROCESSING',
                            'COMPLETED', 'FAILED'
                        )
                    ),
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_error TEXT,
                    lease_owner TEXT,
                    lease_expires_at TEXT,
                    UNIQUE (operation_id, destination)
                )
            """))

    def tearDown(self):
        self.engine.dispose()

    def test_idempotency_insert_and_read(self):
        with self.backend.begin() as transaction:
            transaction.insert_idempotency_record(
                "op-001",
                "hash-001",
                '{"result":"accepted"}',
                "2026-12-11T10:00:00Z",
            )

        with self.backend.begin() as transaction:
            record = transaction.get_idempotency_record("op-001")

        self.assertEqual(record["request_hash"], "hash-001")
        self.assertEqual(
            record["result_json"],
            '{"result":"accepted"}',
        )

    def test_outbox_lifecycle_and_attempt_count(self):
        with self.backend.begin() as transaction:
            transaction.insert_outbox_record(
                "track-001",
                "op-001",
                "external-service",
                '{"amount":"10"}',
                "2026-12-11T10:00:00Z",
            )

            transaction.transition_outbox(
                "track-001", "PENDING", "PROCESSING",
                "2026-12-11T10:01:00Z",
            )
            transaction.transition_outbox(
                "track-001", "PROCESSING", "FAILED",
                "2026-12-11T10:02:00Z",
                "temporary failure",
            )
            transaction.transition_outbox(
                "track-001", "FAILED", "PENDING",
                "2026-12-11T10:03:00Z",
            )
            transaction.transition_outbox(
                "track-001", "PENDING", "PROCESSING",
                "2026-12-11T10:04:00Z",
            )
            transaction.transition_outbox(
                "track-001", "PROCESSING", "COMPLETED",
                "2026-12-11T10:05:00Z",
            )

        with self.backend.begin() as transaction:
            record = transaction.get_outbox_record("track-001")

        self.assertEqual(record["status"], "COMPLETED")
        self.assertEqual(record["attempts"], 2)

    def test_invalid_transition_is_rejected(self):
        with self.backend.begin() as transaction:
            transaction.insert_outbox_record(
                "track-002",
                "op-002",
                "external-service",
                '{"amount":"5"}',
                "2026-12-11T10:00:00Z",
            )

            with self.assertRaises(ValueError):
                transaction.transition_outbox(
                    "track-002", "PENDING", "COMPLETED",
                    "2026-12-11T10:01:00Z",
                )

    def test_outbox_and_idempotency_rollback_together(self):
        with self.assertRaisesRegex(RuntimeError, "forced failure"):
            with self.backend.begin() as transaction:
                transaction.insert_idempotency_record(
                    "op-003",
                    "hash-003",
                    '{"result":"accepted"}',
                    "2026-12-11T10:00:00Z",
                )
                transaction.insert_outbox_record(
                    "track-003",
                    "op-003",
                    "external-service",
                    '{"amount":"20"}',
                    "2026-12-11T10:00:00Z",
                )
                raise RuntimeError("forced failure")

        with self.backend.begin() as transaction:
            self.assertIsNone(
                transaction.get_idempotency_record("op-003")
            )
            self.assertIsNone(
                transaction.get_outbox_record("track-003")
            )


    def _create_dispatcher(self, destination):
        return self.native_engine.create_outbox_dispatcher(destination)

    def _insert_dispatch_record(self, tracking_id, operation_id):
        with self.native_engine.transaction() as transaction:
            transaction.insert_outbox_record(
                tracking_id,
                operation_id,
                "external-service",
                '{"amount":"10"}',
                "2026-12-12T08:00:00Z",
            )

    def test_dispatch_delivers_and_completes(self):
        class Destination:
            name = "external-service"

            def __init__(self):
                self.effects = {}
                self.deliveries = 0

            def get_status(self, *, idempotency_key):
                return (
                    DestinationStatus.COMPLETED
                    if idempotency_key in self.effects
                    else DestinationStatus.NOT_FOUND
                )

            def deliver(self, *, idempotency_key, payload):
                self.deliveries += 1
                self.effects[idempotency_key] = dict(payload)

        self._insert_dispatch_record("track-dispatch-1", "op-dispatch-1")
        destination = Destination()
        dispatcher = self._create_dispatcher(destination)

        result = dispatcher.dispatch("track-dispatch-1")

        self.assertEqual(result, OutboxDispatchStatus.COMPLETED)
        self.assertEqual(destination.deliveries, 1)
        self.assertEqual(
            destination.effects["op-dispatch-1"],
            {"amount": "10"},
        )

        with self.native_engine.transaction() as transaction:
            record = transaction.get_outbox_record("track-dispatch-1")

        self.assertEqual(record["status"], "COMPLETED")
        self.assertEqual(record["attempts"], 1)

    def test_completed_dispatch_is_not_delivered_again(self):
        class Destination:
            name = "external-service"

            def __init__(self):
                self.deliveries = 0
                self.effects = set()

            def get_status(self, *, idempotency_key):
                return (
                    DestinationStatus.COMPLETED
                    if idempotency_key in self.effects
                    else DestinationStatus.NOT_FOUND
                )

            def deliver(self, *, idempotency_key, payload):
                self.deliveries += 1
                self.effects.add(idempotency_key)

        self._insert_dispatch_record("track-dispatch-2", "op-dispatch-2")
        destination = Destination()
        dispatcher = self._create_dispatcher(destination)

        self.assertEqual(
            dispatcher.dispatch("track-dispatch-2"),
            OutboxDispatchStatus.COMPLETED,
        )
        self.assertEqual(
            dispatcher.dispatch("track-dispatch-2"),
            OutboxDispatchStatus.COMPLETED,
        )
        self.assertEqual(destination.deliveries, 1)

    def test_processing_record_recovers_from_destination_confirmation(self):
        class Destination:
            name = "external-service"

            def __init__(self):
                self.effects = {"op-dispatch-3": {"amount": "10"}}
                self.deliveries = 0

            def get_status(self, *, idempotency_key):
                return (
                    DestinationStatus.COMPLETED
                    if idempotency_key in self.effects
                    else DestinationStatus.NOT_FOUND
                )

            def deliver(self, *, idempotency_key, payload):
                self.deliveries += 1

        self._insert_dispatch_record("track-dispatch-3", "op-dispatch-3")

        with self.native_engine.transaction() as transaction:
            transaction.transition_outbox(
                "track-dispatch-3",
                "PENDING",
                "PROCESSING",
                "2026-12-12T08:01:00Z",
            )

        destination = Destination()
        dispatcher = self._create_dispatcher(destination)

        result = dispatcher.dispatch("track-dispatch-3")

        self.assertEqual(result, OutboxDispatchStatus.COMPLETED)
        self.assertEqual(destination.deliveries, 0)

        with self.native_engine.transaction() as transaction:
            record = transaction.get_outbox_record("track-dispatch-3")

        self.assertEqual(record["status"], "COMPLETED")
        self.assertEqual(record["attempts"], 1)

    def test_definitive_destination_rejection_marks_failed(self):
        class Destination:
            name = "external-service"

            def get_status(self, *, idempotency_key):
                return DestinationStatus.NOT_FOUND

            def deliver(self, *, idempotency_key, payload):
                raise DestinationDeliveryRejected("account rejected")

        self._insert_dispatch_record("track-rejected", "op-rejected")
        dispatcher = self._create_dispatcher(Destination())

        result = dispatcher.dispatch("track-rejected")

        self.assertEqual(result, OutboxDispatchStatus.FAILED)

        with self.native_engine.transaction() as transaction:
            record = transaction.get_outbox_record("track-rejected")

        self.assertEqual(record["status"], "FAILED")
        self.assertEqual(record["last_error"], "account rejected")
        self.assertEqual(record["attempts"], 1)

    def test_unknown_delivery_outcome_stays_processing(self):
        class Destination:
            name = "external-service"

            def __init__(self):
                self.deliveries = 0

            def get_status(self, *, idempotency_key):
                return DestinationStatus.NOT_FOUND

            def deliver(self, *, idempotency_key, payload):
                self.deliveries += 1
                raise DestinationDeliveryUnknown("connection lost")

        self._insert_dispatch_record("track-unknown", "op-unknown")
        destination = Destination()
        dispatcher = self._create_dispatcher(destination)

        result = dispatcher.dispatch("track-unknown")

        self.assertEqual(result, OutboxDispatchStatus.PROCESSING)
        self.assertEqual(destination.deliveries, 1)

        with self.native_engine.transaction() as transaction:
            record = transaction.get_outbox_record("track-unknown")

        self.assertEqual(record["status"], "PROCESSING")
        self.assertEqual(record["attempts"], 1)

    def test_unknown_destination_status_does_not_redeliver(self):
        class Destination:
            name = "external-service"

            def __init__(self):
                self.deliveries = 0

            def get_status(self, *, idempotency_key):
                return DestinationStatus.UNKNOWN

            def deliver(self, *, idempotency_key, payload):
                self.deliveries += 1

        self._insert_dispatch_record("track-dispatch-4", "op-dispatch-4")

        with self.native_engine.transaction() as transaction:
            transaction.transition_outbox(
                "track-dispatch-4",
                "PENDING",
                "PROCESSING",
                "2026-12-12T08:01:00Z",
            )

        destination = Destination()
        dispatcher = self._create_dispatcher(destination)

        result = dispatcher.dispatch("track-dispatch-4")

        self.assertEqual(result, OutboxDispatchStatus.PROCESSING)
        self.assertEqual(destination.deliveries, 0)

        with self.native_engine.transaction() as transaction:
            record = transaction.get_outbox_record("track-dispatch-4")

        self.assertEqual(record["status"], "PROCESSING")
        self.assertEqual(record["attempts"], 1)


    def test_recover_expired_processing_after_restart(self):
        class Destination:
            name = "external-service"

            def __init__(self):
                self.effects = {"op-recovery-1": {"amount": "10"}}
                self.deliveries = 0

            def get_status(self, *, idempotency_key):
                return (
                    DestinationStatus.COMPLETED
                    if idempotency_key in self.effects
                    else DestinationStatus.NOT_FOUND
                )

            def deliver(self, *, idempotency_key, payload):
                self.deliveries += 1
                self.effects[idempotency_key] = dict(payload)

        self._insert_dispatch_record("track-recovery-1", "op-recovery-1")

        with self.native_engine.transaction() as transaction:
            transaction.transition_outbox(
                "track-recovery-1",
                "PENDING",
                "PROCESSING",
                "2026-12-12T08:01:00Z",
            )

        with self.engine.begin() as connection:
            connection.execute(
                text("""
                    UPDATE ledger_outbox
                    SET lease_owner = :owner,
                        lease_expires_at = :expired
                    WHERE tracking_id = :tracking_id
                """),
                {
                    "owner": "old-worker",
                    "expired": "2020-01-01T00:00:00+00:00",
                    "tracking_id": "track-recovery-1",
                },
            )

        destination = Destination()
        dispatcher = self._create_dispatcher(destination)

        recovered = dispatcher.recover_pending(
            worker_id="new-worker",
            limit=10,
            lease_seconds=60,
        )

        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0][0], "track-recovery-1")
        self.assertEqual(
            recovered[0][1],
            OutboxDispatchStatus.COMPLETED,
        )
        self.assertEqual(destination.deliveries, 0)

        with self.native_engine.transaction() as transaction:
            record = transaction.get_outbox_record("track-recovery-1")

        self.assertEqual(record["status"], "COMPLETED")
        self.assertEqual(record["attempts"], 2)

        with self.engine.begin() as connection:
            lease = connection.execute(
                text("""
                    SELECT lease_owner, lease_expires_at
                    FROM ledger_outbox
                    WHERE tracking_id = :tracking_id
                """),
                {"tracking_id": "track-recovery-1"},
            ).mappings().one()

        self.assertIsNone(lease["lease_owner"])
        self.assertIsNone(lease["lease_expires_at"])


    def test_stale_worker_cannot_transition_reclaimed_outbox(self):
        from datetime import datetime, timedelta, timezone

        tracking_id = "track-fencing-1"
        old_owner = "worker-one:old-token"
        new_owner = "worker-one:new-token"

        self._insert_dispatch_record(tracking_id, "op-fencing-1")

        now = datetime.now(timezone.utc)
        now_text = now.isoformat()
        expired_text = (now - timedelta(seconds=60)).isoformat()
        new_expiry = (now + timedelta(seconds=60)).isoformat()

        with self.native_engine.transaction() as transaction:
            transaction.transition_outbox(
                tracking_id, "PENDING", "PROCESSING", now_text
            )

        with self.engine.begin() as connection:
            connection.execute(
                text("""
                    UPDATE ledger_outbox
                    SET lease_owner = :owner,
                        lease_expires_at = :expiry
                    WHERE tracking_id = :tracking_id
                """),
                {
                    "owner": old_owner,
                    "expiry": expired_text,
                    "tracking_id": tracking_id,
                },
            )

        with self.native_engine.transaction(immediate=True) as transaction:
            claimed = transaction.claim_outbox(
                tracking_id, new_owner, now_text, new_expiry
            )
        self.assertTrue(claimed)

        with self.assertRaises(ValueError):
            with self.native_engine.transaction(immediate=True) as transaction:
                transaction.transition_outbox(
                    tracking_id,
                    "PROCESSING",
                    "COMPLETED",
                    now_text,
                    lease_owner=old_owner,
                )

        with self.engine.begin() as connection:
            lease = connection.execute(
                text("""
                    SELECT status, lease_owner
                    FROM ledger_outbox
                    WHERE tracking_id = :tracking_id
                """),
                {"tracking_id": tracking_id},
            ).mappings().one()

        self.assertEqual(lease["status"], "PROCESSING")
        self.assertEqual(lease["lease_owner"], new_owner)

        with self.native_engine.transaction(immediate=True) as transaction:
            transaction.transition_outbox(
                tracking_id,
                "PROCESSING",
                "COMPLETED",
                datetime.now(timezone.utc).isoformat(),
                lease_owner=new_owner,
            )

    def test_outbox_claim_is_atomic_between_workers(self):
        from datetime import datetime, timedelta, timezone

        self._insert_dispatch_record("track-claim-1", "op-claim-1")

        now = datetime.now(timezone.utc)
        now_text = now.isoformat()
        expiry_text = (now + timedelta(seconds=60)).isoformat()

        with self.native_engine.transaction() as transaction:
            candidates = transaction.list_recoverable_outbox(
                now_text,
                limit=10,
            )
            self.assertIn(
                "track-claim-1",
                [item["tracking_id"] for item in candidates],
            )

            first_claim = transaction.claim_outbox(
                "track-claim-1",
                "worker-one",
                now_text,
                expiry_text,
            )
            second_claim = transaction.claim_outbox(
                "track-claim-1",
                "worker-two",
                now_text,
                expiry_text,
            )

        self.assertTrue(first_claim)
        self.assertFalse(second_claim)

        with self.engine.begin() as connection:
            lease = connection.execute(
                text("""
                    SELECT status, lease_owner
                    FROM ledger_outbox
                    WHERE tracking_id = :tracking_id
                """),
                {"tracking_id": "track-claim-1"},
            ).mappings().one()

        self.assertEqual(lease["status"], "PROCESSING")
        self.assertEqual(lease["lease_owner"], "worker-one")


if __name__ == "__main__":
    unittest.main()
