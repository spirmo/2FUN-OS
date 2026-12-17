import unittest

from sqlalchemy import create_engine, text

from platform_core.native_ledger.engine import NativeLedgerEngine
from platform_core.native_ledger.contracts import (
    NativeLedgerFeeDetails,
    NativeLedgerTransactionRecord,
    NativeLedgerIssueRequest,
    NativeLedgerTransferRequest,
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
                CREATE TABLE ledger_balances (
                    account TEXT PRIMARY KEY,
                    amount TEXT NOT NULL
                )
            """))
            connection.execute(text("""
                CREATE TABLE ledger_transfers (
                    tx_id TEXT PRIMARY KEY,
                    sender TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    amount TEXT NOT NULL,
            requested_value TEXT,
            requested_unit_code TEXT
                )
            """))
            connection.execute(text("""
                CREATE TABLE ledger_issuances (
                    tx_id TEXT PRIMARY KEY,
                    recipient TEXT NOT NULL,
                    amount TEXT NOT NULL,
            requested_value TEXT,
            requested_unit_code TEXT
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
                text("""INSERT INTO ledger_transfers
                (tx_id, sender, recipient, amount, requested_value, requested_unit_code)
                VALUES (:id, :sender, :recipient, :amount, :requested_value, :requested_unit_code)"""),
                {
                    "id": "transfer-001",
                    "sender": "alice",
                    "recipient": "bob",
                    "amount": "125",
                    "requested_value": "1.25",
                    "requested_unit_code": "SHIR",
                },
            )

        with self.ledger.transaction() as transaction:
            record = transaction.get_transaction("transfer-001")

        self.assertIsInstance(record, NativeLedgerTransactionRecord)
        self.assertEqual(record.operation_type, "TRANSFER")
        self.assertEqual(record.sender, "alice")
        self.assertEqual(record.recipient, "bob")
        self.assertEqual(record.amount_base_units, 125)
        self.assertEqual(record.requested_value, "1.25")
        self.assertEqual(record.requested_unit_code, "SHIR")
        self.assertIsNone(record.fee_details)

    def test_reads_issuance_record(self):
        self.insert_operation("issue-001", "ISSUANCE")
        with self.database.begin() as connection:
            connection.execute(
                text("""INSERT INTO ledger_issuances
                (tx_id, recipient, amount, requested_value, requested_unit_code)
                VALUES (:id, :recipient, :amount, :requested_value, :requested_unit_code)"""),
                {
                    "id": "issue-001",
                    "recipient": "alice",
                    "amount": "500",
                    "requested_value": "2.00",
                    "requested_unit_code": "2FUNC",
                },
            )

        with self.ledger.transaction() as transaction:
            record = transaction.get_transaction("issue-001")

        self.assertEqual(record.operation_type, "ISSUANCE")
        self.assertIsNone(record.sender)
        self.assertEqual(record.recipient, "alice")
        self.assertEqual(record.amount_base_units, 500)
        self.assertEqual(record.requested_value, "2.00")
        self.assertEqual(record.requested_unit_code, "2FUNC")
        self.assertIsNone(record.fee_details)

    def test_reads_transfer_with_fee_details(self):
        self.insert_operation("transfer-fee-001", "TRANSFER")
        with self.database.begin() as connection:
            connection.execute(
                text("INSERT INTO ledger_transfers (tx_id, sender, recipient, amount) VALUES (:id, :sender, :recipient, :amount)"),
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

    def test_engine_persists_and_reads_requested_values(self):
        with self.ledger.transaction() as transaction:
            issued = transaction.issue(
                NativeLedgerIssueRequest(
                    operation_id="ad008-issue-001",
                    recipient="alice",
                    amount_base_units=1000,
                    requested_value="10.00",
                    requested_unit_code="SHIR",
                )
            )

            transferred = transaction.transfer(
                NativeLedgerTransferRequest(
                    operation_id="ad008-transfer-001",
                    sender="alice",
                    recipient="bob",
                    amount_base_units=125,
                    requested_value="1.25",
                    requested_unit_code="SHIR",
                )
            )

        self.assertEqual(issued.requested_value, "10.00")
        self.assertEqual(issued.requested_unit_code, "SHIR")
        self.assertEqual(transferred.requested_value, "1.25")
        self.assertEqual(transferred.requested_unit_code, "SHIR")

        with self.ledger.transaction() as transaction:
            issuance = transaction.get_transaction("ad008-issue-001")
            transfer = transaction.get_transaction("ad008-transfer-001")

        self.assertEqual(issuance.requested_value, "10.00")
        self.assertEqual(issuance.requested_unit_code, "SHIR")
        self.assertEqual(transfer.requested_value, "1.25")
        self.assertEqual(transfer.requested_unit_code, "SHIR")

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


    def add_ad013_temporal_columns(self):
        temporal_columns = (
            "pricing_decision_at",
            "price_valid_from",
            "price_valid_until",
            "executed_at",
        )
        with self.database.begin() as connection:
            for table in ("ledger_transfers", "ledger_issuances"):
                for column in temporal_columns:
                    connection.execute(text(
                        f"ALTER TABLE {table} ADD COLUMN {column} TEXT"
                    ))

    def test_ad013_reads_transfer_temporal_evidence(self):
        self.add_ad013_temporal_columns()
        self.insert_operation("ad013-transfer-001", "TRANSFER")

        expected = {
            "pricing_decision_at": "2026-12-16T08:00:00+00:00",
            "price_valid_from": "2026-12-16T08:00:00+00:00",
            "price_valid_until": "2026-12-16T09:00:00+00:00",
            "executed_at": "2026-12-16T08:30:00+00:00",
        }

        with self.database.begin() as connection:
            connection.execute(text("""
                INSERT INTO ledger_transfers (
                    tx_id, sender, recipient, amount,
                    requested_value, requested_unit_code,
                    pricing_decision_at, price_valid_from,
                    price_valid_until, executed_at
                ) VALUES (
                    :id, 'alice', 'bob', '100',
                    '1.00', 'SHIR',
                    :pricing_decision_at, :price_valid_from,
                    :price_valid_until, :executed_at
                )
            """), {"id": "ad013-transfer-001", **expected})

        with self.ledger.transaction() as transaction:
            record = transaction.get_transaction("ad013-transfer-001")

        for name, value in expected.items():
            self.assertEqual(getattr(record, name), value)

    def test_ad013_reads_issuance_temporal_evidence(self):
        self.add_ad013_temporal_columns()
        self.insert_operation("ad013-issuance-001", "ISSUANCE")

        expected = {
            "pricing_decision_at": "2026-12-16T08:00:00+00:00",
            "price_valid_from": "2026-12-16T08:00:00+00:00",
            "price_valid_until": "2026-12-16T09:00:00+00:00",
            "executed_at": "2026-12-16T08:30:00+00:00",
        }

        with self.database.begin() as connection:
            connection.execute(text("""
                INSERT INTO ledger_issuances (
                    tx_id, recipient, amount,
                    requested_value, requested_unit_code,
                    pricing_decision_at, price_valid_from,
                    price_valid_until, executed_at
                ) VALUES (
                    :id, 'alice', '500',
                    '5.00', '2FUNC',
                    :pricing_decision_at, :price_valid_from,
                    :price_valid_until, :executed_at
                )
            """), {"id": "ad013-issuance-001", **expected})

        with self.ledger.transaction() as transaction:
            record = transaction.get_transaction("ad013-issuance-001")

        for name, value in expected.items():
            self.assertEqual(getattr(record, name), value)


if __name__ == "__main__":
    unittest.main()
