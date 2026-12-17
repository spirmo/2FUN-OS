import unittest

from sqlalchemy import create_engine, text

from platform_core.native_ledger.engine import NativeLedgerEngine
from platform_core.native_ledger.contracts import (
    CompensationRequest,
    NativeLedgerTransferRequest,
    TransferWithFeeRequest,
    DuplicateOperationError,
)


class NativeLedgerCompensationTests(unittest.TestCase):

    def setUp(self):
        self.database = create_engine("sqlite://")
        self.ledger = NativeLedgerEngine(self.database)

        with self.database.begin() as connection:
            connection.exec_driver_sql("""
                CREATE TABLE ledger_operations (
                    tx_id TEXT PRIMARY KEY,
                    operation_type TEXT NOT NULL
                )
            """)
            connection.exec_driver_sql("""
                CREATE TABLE ledger_transfers (
                    tx_id TEXT PRIMARY KEY,
                    sender TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    amount TEXT NOT NULL,
                            requested_value TEXT,
                            requested_unit_code TEXT
                )
            """)
            connection.exec_driver_sql("""
                CREATE TABLE ledger_issuances (
                    tx_id TEXT PRIMARY KEY,
                    recipient TEXT NOT NULL,
                    amount TEXT NOT NULL,
                            requested_value TEXT,
                            requested_unit_code TEXT
                )
            """)
            connection.exec_driver_sql("""
                CREATE TABLE ledger_fee_payments (
                    tx_id TEXT PRIMARY KEY,
                    payer TEXT NOT NULL,
                    transfer_recipient TEXT NOT NULL,
                    fee_recipient TEXT NOT NULL,
                    operation_type TEXT NOT NULL,
                    resource_units INTEGER NOT NULL,
                    fee_drika TEXT NOT NULL,
                    fee_base_units TEXT NOT NULL
                )
            """)
            connection.exec_driver_sql("""
                CREATE TABLE ledger_balances (
                    account TEXT PRIMARY KEY,
                    amount TEXT NOT NULL
                )
            """)
            connection.exec_driver_sql("""
                CREATE TABLE ledger_compensations (
                    compensation_operation_id TEXT PRIMARY KEY,
                    original_operation_id TEXT NOT NULL UNIQUE,
                    reason TEXT NOT NULL,
                    FOREIGN KEY (original_operation_id)
                        REFERENCES ledger_operations(tx_id)
                )
            """)
            connection.exec_driver_sql("""
                CREATE TRIGGER compensation_global_id_insert
                BEFORE INSERT ON ledger_compensations
                WHEN EXISTS (
                    SELECT 1 FROM ledger_operations
                    WHERE tx_id = NEW.compensation_operation_id
                )
                BEGIN
                    SELECT RAISE(ABORT, 'duplicate global operation ID');
                END
            """)
            connection.exec_driver_sql("""
                CREATE TRIGGER operation_global_id_insert
                BEFORE INSERT ON ledger_operations
                WHEN EXISTS (
                    SELECT 1 FROM ledger_compensations
                    WHERE compensation_operation_id = NEW.tx_id
                )
                BEGIN
                    SELECT RAISE(ABORT, 'duplicate global operation ID');
                END
            """)

            for account, amount in (
                ("alice", 1000),
                ("bob", 0),
                ("treasury", 0),
            ):
                connection.execute(
                    text("""
                        INSERT INTO ledger_balances(account, amount)
                        VALUES (:account, :amount)
                    """),
                    {"account": account, "amount": str(amount)},
                )

    def tearDown(self):
        self.database.dispose()

    def balances(self):
        with self.database.connect() as connection:
            rows = connection.execute(
                text("SELECT account, amount FROM ledger_balances")
            ).fetchall()
        return {account: int(amount) for account, amount in rows}

    def create_transfer(self):
        with self.ledger.transaction() as transaction:
            transaction.transfer(
                NativeLedgerTransferRequest(
                    operation_id="transfer-001",
                    sender="alice",
                    recipient="bob",
                    amount_base_units=300,
                )
            )

    def test_compensates_ordinary_transfer(self):
        self.create_transfer()

        with self.ledger.transaction() as transaction:
            result = transaction.compensate(
                CompensationRequest(
                    operation_id="comp-001",
                    original_operation_id="transfer-001",
                    reason="approved correction",
                )
            )

        self.assertEqual(self.balances()["alice"], 1000)
        self.assertEqual(self.balances()["bob"], 0)
        self.assertEqual(result.amount_base_units, 300)
        self.assertEqual(result.original_operation_id, "transfer-001")

    def test_compensates_transfer_with_fee(self):
        with self.ledger.transaction() as transaction:
            transaction.transfer_with_fee(
                TransferWithFeeRequest(
                    operation_id="transfer-fee-001",
                    sender="alice",
                    recipient="bob",
                    amount_base_units=300,
                    fee_recipient="treasury",
                    fee_drika=2,
                    fee_base_units=20,
                    operation_type="TRANSFER",
                    resource_units=1,
                )
            )

        with self.ledger.transaction() as transaction:
            result = transaction.compensate(
                CompensationRequest(
                    operation_id="comp-fee-001",
                    original_operation_id="transfer-fee-001",
                    reason="approved fee correction",
                )
            )

        balances = self.balances()
        self.assertEqual(balances["alice"], 1000)
        self.assertEqual(balances["bob"], 0)
        self.assertEqual(balances["treasury"], 0)
        self.assertEqual(result.fee_base_units, 20)
        self.assertEqual(result.sender_balance_after, 1000)

    def test_duplicate_compensation_is_rejected(self):
        self.create_transfer()

        request = CompensationRequest(
            operation_id="comp-001",
            original_operation_id="transfer-001",
            reason="approved correction",
        )

        with self.ledger.transaction() as transaction:
            transaction.compensate(request)

        with self.assertRaises(DuplicateOperationError):
            with self.ledger.transaction() as transaction:
                transaction.compensate(
                    CompensationRequest(
                        operation_id="comp-002",
                        original_operation_id="transfer-001",
                        reason="duplicate correction",
                    )
                )

    def test_failed_balance_write_rolls_back_compensation(self):
        self.create_transfer()
        before = self.balances()

        with self.database.begin() as connection:
            connection.exec_driver_sql("""
                CREATE TRIGGER reject_bob_balance_update
                BEFORE UPDATE ON ledger_balances
                WHEN OLD.account = 'bob'
                BEGIN
                    SELECT RAISE(ABORT, 'forced balance write failure');
                END
            """)

        with self.assertRaises(Exception):
            with self.ledger.transaction() as transaction:
                transaction.compensate(
                    CompensationRequest(
                        operation_id="comp-rollback-001",
                        original_operation_id="transfer-001",
                        reason="rollback test",
                    )
                )

        self.assertEqual(self.balances(), before)

        with self.database.connect() as connection:
            count = connection.execute(
                text("SELECT COUNT(*) FROM ledger_compensations")
            ).scalar_one()

        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
