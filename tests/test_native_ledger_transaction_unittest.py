import unittest

from platform_core.native_ledger.transaction import LedgerTransaction


class FakeParticipant:
    participant_id = "participant-001"

    def __init__(self, fail=False):
        self.fail = fail
        self.executions = 0

    def execute(self, transaction):
        self.executions += 1
        if self.fail:
            raise RuntimeError("participant failed")


class NativeLedgerTransactionTests(unittest.TestCase):

    def test_transaction_starts_active(self):
        transaction = LedgerTransaction()
        self.assertTrue(transaction.is_active)

    def test_transaction_can_be_closed(self):
        transaction = LedgerTransaction()
        transaction.close()
        self.assertFalse(transaction.is_active)

    def test_closed_transaction_rejects_use(self):
        transaction = LedgerTransaction()
        transaction.close()
        with self.assertRaises(RuntimeError):
            transaction.enlist(FakeParticipant())

    def test_participant_is_enlisted_once(self):
        transaction = LedgerTransaction()
        participant = FakeParticipant()
        transaction.enlist(participant)
        with self.assertRaises(ValueError):
            transaction.enlist(participant)

    def test_invalid_participant_is_rejected(self):
        transaction = LedgerTransaction()
        with self.assertRaises(TypeError):
            transaction.enlist(object())


class NativeLedgerTransferDispatchTests(unittest.TestCase):
    def test_transfer_dispatches_to_engine_handler(self):
        calls = []
        transaction = LedgerTransaction(
            transfer_handler=lambda request: calls.append(request) or "result"
        )
        request = object()

        self.assertEqual(transaction.transfer(request), "result")
        self.assertEqual(calls, [request])

    def test_closed_transaction_rejects_transfer(self):
        transaction = LedgerTransaction(transfer_handler=lambda request: "result")
        transaction.close()

        with self.assertRaises(RuntimeError):
            transaction.transfer(object())


class FakeStorageBoundary:
    def __init__(self):
        self.outcome = None

    from contextlib import contextmanager

    @contextmanager
    def begin(self, immediate=True):
        try:
            yield
        except BaseException:
            self.outcome = "rollback"
            raise
        else:
            self.outcome = "commit"


class EngineParticipantTests(unittest.TestCase):

    def setUp(self):
        from platform_core.native_ledger.engine import NativeLedgerEngine

        self.engine = NativeLedgerEngine.__new__(NativeLedgerEngine)
        self.storage = FakeStorageBoundary()
        self.engine._storage_backend = self.storage

    def test_engine_executes_participant_before_commit(self):
        participant = FakeParticipant()

        with self.engine.transaction() as transaction:
            transaction.enlist(participant)

        self.assertEqual(participant.executions, 1)
        self.assertEqual(self.storage.outcome, "commit")
        self.assertFalse(transaction.is_active)

    def test_participant_failure_reaches_rollback_boundary(self):
        participant = FakeParticipant(fail=True)

        with self.assertRaisesRegex(RuntimeError, "participant failed"):
            with self.engine.transaction() as transaction:
                transaction.enlist(participant)

        self.assertEqual(participant.executions, 1)
        self.assertEqual(self.storage.outcome, "rollback")
        self.assertFalse(transaction.is_active)



class SQLiteStorageBackendTests(unittest.TestCase):

    def setUp(self):
        from sqlalchemy import create_engine, text
        from platform_core.native_ledger.storage import SQLiteStorageBackend

        self.engine = create_engine("sqlite://")
        self.backend = SQLiteStorageBackend(self.engine)

        with self.engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE ledger_operations "
                "(tx_id TEXT PRIMARY KEY, operation_type TEXT)"
            ))

    def tearDown(self):
        self.engine.dispose()

    def test_storage_backend_rolls_back_failed_transaction(self):
        with self.assertRaisesRegex(RuntimeError, "forced failure"):
            with self.backend.begin() as transaction:
                transaction.insert_operation("rollback-001")
                raise RuntimeError("forced failure")

        with self.backend.begin() as transaction:
            self.assertFalse(
                transaction.operation_exists("rollback-001")
            )


    def test_engine_reads_balance_inside_transaction(self):
        from sqlalchemy import text
        from platform_core.native_ledger.engine import NativeLedgerEngine

        with self.engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE ledger_balances "
                "(account TEXT PRIMARY KEY, amount INTEGER NOT NULL)"
            ))
            connection.execute(
                text("INSERT INTO ledger_balances (account, amount) VALUES (:account, :amount)"),
                {"account": "alice", "amount": 125},
            )

        ledger_engine = NativeLedgerEngine(self.engine)

        with ledger_engine.transaction() as transaction:
            self.assertEqual(transaction.get_balance("alice"), 125)
            self.assertEqual(transaction.get_balance("unknown"), 0)

        with self.assertRaises(RuntimeError):
            transaction.get_balance("alice")


if __name__ == "__main__":
    unittest.main()
