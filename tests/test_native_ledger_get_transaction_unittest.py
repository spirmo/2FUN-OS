import unittest

from sqlalchemy import create_engine, text

from platform_core.native_ledger.engine import NativeLedgerEngine
from platform_core.native_ledger.contracts import (
    NativeLedgerFeeDetails,
    NativeLedgerTransactionRecord,
)


class NativeLedgerGetTransactionTests(unittest.TestCase):

    def setUp(self):
        self.database = create_engine("sqlite://")
        self.ledger = NativeLedgerEngine(self.database)

        with self.database.begin() as connection:
            connection.execute(text("""
                CREATE TABLE ledger_operations (
                    tx_id TEXT PRIMARY KEY,
                    operation_type TEXT NOT NULL
                )
            """))
            connection.execute(text("""
                CREATE TABLE ledger_transfers (
                    tx_id TEXT PRIMARY KEY,
                    sender TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    amount TEXT NOT NULL
                )
            """))
            connection.execute(text("""
                CREATE TABLE ledger_issuances (
                    tx_id TEXT PRIMARY KEY,
                    recipient TEXT NOT NULL,
                    amount TEXT NOT NULL
                )
            """))
            connection.execute(text("""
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
            """))

    def tearDown(self):
        self.database.dispose()

    def insert_operation(self, operation_id, operation_type):
        with self.database.begin() as connection:
            connection.execute(
                text("INSERT INTO ledger_operations VALUES (:id, :type)"),
                {"id": operation_id, "type": operation_type},
            )

    def test_reads_transfer_record(self):
        self.insert_operation("transfer-001", "TRANSFER")
        with self.database.begin() as connection:
            connection.execute(
                text("INSERT INTO ledger_transfers VALUES (:id, :sender, :recipient, :amount)"),
                {
                    "id": "transfer-001",
                    "sender": "alice",
                    "recipient": "bob",
                    "amount": "125",
                },
            )

        with self.ledger.transaction() as transaction:
            record = transaction.get_transaction("transfer-001")

        self.assertIsInstance(record, NativeLedgerTransactionRecord)
        self.assertEqual(record.operation_type, "TRANSFER")
        self.assertEqual(record.sender, "alice")
        self.assertEqual(record.recipient, "bob")
        self.assertEqual(record.amount_base_units, 125)
        self.assertIsNone(record.fee_details)

    def test_reads_issuance_record(self):
        self.insert_operation("issue-001", "ISSUANCE")
        with self.database.begin() as connection:
            connection.execute(
                text("INSERT INTO ledger_issuances VALUES (:id, :recipient, :amount)"),
                {"id": "issue-001", "recipient": "alice", "amount": "500"},
            )

        with self.ledger.transaction() as transaction:
            record = transaction.get_transaction("issue-001")

        self.assertEqual(record.operation_type, "ISSUANCE")
        self.assertIsNone(record.sender)
        self.assertEqual(record.recipient, "alice")
        self.assertEqual(record.amount_base_units, 500)
        self.assertIsNone(record.fee_details)

    def test_reads_transfer_with_fee_details(self):
        self.insert_operation("transfer-fee-001", "TRANSFER")
        with self.database.begin() as connection:
            connection.execute(
                text("INSERT INTO ledger_transfers VALUES (:id, :sender, :recipient, :amount)"),
                {
                    "id": "transfer-fee-001",
                    "sender": "alice",
                    "recipient": "bob",
                    "amount": "250",
                },
            )
            connection.execute(text("""
                INSERT INTO ledger_fee_payments
                VALUES (:id, :payer, :recipient, :fee_recipient,
                        :operation_type, :units, :drika, :base)
            """), {
                "id": "transfer-fee-001",
                "payer": "alice",
                "recipient": "bob",
                "fee_recipient": "treasury",
                "operation_type": "TRANSFER",
                "units": 3,
                "drika": "2",
                "base": "2000000000000000000",
            })

        with self.ledger.transaction() as transaction:
            record = transaction.get_transaction("transfer-fee-001")

        self.assertIsInstance(record.fee_details, NativeLedgerFeeDetails)
        self.assertEqual(record.fee_details.fee_recipient, "treasury")
        self.assertEqual(record.fee_details.fee_drika, 2)
        self.assertEqual(record.fee_details.fee_base_units, 2000000000000000000)
        self.assertEqual(record.fee_details.resource_units, 3)

    def test_unknown_operation_returns_none(self):
        with self.ledger.transaction() as transaction:
            self.assertIsNone(transaction.get_transaction("unknown-001"))

    def test_inconsistent_transfer_record_is_rejected(self):
        self.insert_operation("broken-001", "TRANSFER")

        with self.ledger.transaction() as transaction:
            with self.assertRaisesRegex(ValueError, "inconsistent transfer"):
                transaction.get_transaction("broken-001")

    def test_closed_transaction_rejects_transaction_read(self):
        with self.ledger.transaction() as transaction:
            pass

        with self.assertRaises(RuntimeError):
            transaction.get_transaction("unknown-001")


if __name__ == "__main__":
    unittest.main()
