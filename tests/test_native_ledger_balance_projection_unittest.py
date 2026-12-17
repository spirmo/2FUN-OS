import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from sqlalchemy import create_engine, text

from platform_core.native_ledger.contracts import CompensationRequest
from platform_core.native_ledger.engine import NativeLedgerEngine
from db.migrations.create_native_ledger_tables import run_migration


class NativeLedgerBalanceProjectionTests(unittest.TestCase):
    def setUp(self):
        self.database = create_engine("sqlite://")
        self.ledger = NativeLedgerEngine(self.database)
        self.create_schema(self.database)
        self.seed_balances(self.database)

    def tearDown(self):
        self.database.dispose()

    @staticmethod
    def create_schema(database):
        with database.begin() as connection:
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
                    amount TEXT NOT NULL
                )
            """)
            connection.exec_driver_sql("""
                CREATE TABLE ledger_issuances (
                    tx_id TEXT PRIMARY KEY,
                    recipient TEXT NOT NULL,
                    amount TEXT NOT NULL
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

    @staticmethod
    def seed_balances(database):
        with database.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO ledger_balances(account, amount)
                    VALUES ('old-account', '777')
                """)
            )

    def balances(self, database=None):
        database = database or self.database
        with database.connect() as connection:
            rows = connection.execute(
                text("SELECT account, amount FROM ledger_balances")
            ).fetchall()
        return {account: int(amount) for account, amount in rows}

    def add_issuance(self, operation_id, recipient, amount):
        with self.database.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO ledger_issuances(tx_id, recipient, amount)
                    VALUES (:tx, :recipient, :amount)
                """),
                {"tx": operation_id, "recipient": recipient,
                 "amount": str(amount)},
            )

    def add_transfer(self, operation_id, sender, recipient, amount):
        with self.database.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO ledger_operations(tx_id, operation_type)
                    VALUES (:tx, 'TRANSFER')
                """),
                {"tx": operation_id},
            )
            connection.execute(
                text("""
                    INSERT INTO ledger_transfers(tx_id, sender, recipient, amount)
                    VALUES (:tx, :sender, :recipient, :amount)
                """),
                {"tx": operation_id, "sender": sender,
                 "recipient": recipient, "amount": str(amount)},
            )

    def add_fee(self, operation_id, payer, recipient, fee_recipient,
                fee_base_units, fee_drika=1):
        with self.database.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO ledger_fee_payments(
                        tx_id, payer, transfer_recipient, fee_recipient,
                        operation_type, resource_units, fee_drika,
                        fee_base_units
                    )
                    VALUES (
                        :tx, :payer, :recipient, :fee_recipient,
                        'TRANSFER', 1, :fee_drika, :fee_base_units
                    )
                """),
                {
                    "tx": operation_id,
                    "payer": payer,
                    "recipient": recipient,
                    "fee_recipient": fee_recipient,
                    "fee_drika": str(fee_drika),
                    "fee_base_units": str(fee_base_units),
                },
            )

    def test_rebuild_uses_issuances_and_transfers(self):
        self.add_issuance("issue-1", "alice", 1000)
        self.add_transfer("transfer-1", "alice", "bob", 300)

        result = self.ledger.rebuild_balance_projection()

        self.assertEqual(self.balances(), {"alice": 700, "bob": 300})
        self.assertEqual(result["account_count"], 2)

    def test_rebuild_accounts_for_fee_base_units(self):
        self.add_issuance("issue-1", "alice", 1000)
        self.add_transfer("transfer-1", "alice", "bob", 300)
        self.add_fee(
            "transfer-1", "alice", "bob", "treasury",
            fee_base_units=20, fee_drika=2,
        )

        self.ledger.rebuild_balance_projection()

        self.assertEqual(
            self.balances(),
            {"alice": 680, "bob": 300, "treasury": 20},
        )

    def test_compensation_reverses_transfer_and_fee_once(self):
        self.add_issuance("issue-1", "alice", 1000)
        self.add_transfer("transfer-1", "alice", "bob", 300)
        self.add_fee(
            "transfer-1", "alice", "bob", "treasury",
            fee_base_units=20,
        )

        with self.database.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO ledger_operations(tx_id, operation_type)
                    VALUES ('comp-1', 'COMPENSATION')
                """)
            )
            connection.execute(
                text("""
                    INSERT INTO ledger_compensations(
                        compensation_operation_id, original_operation_id, reason
                    )
                    VALUES ('comp-1', 'transfer-1', 'test correction')
                """)
            )

        first = self.ledger.rebuild_balance_projection()
        second = self.ledger.rebuild_balance_projection()

        expected = {"alice": 1000, "bob": 0, "treasury": 0}
        self.assertEqual(self.balances(), expected)
        self.assertEqual(first, second)

    def test_failed_rebuild_rolls_back_existing_projection(self):
        self.add_issuance("issue-1", "alice", 1000)

        with self.database.begin() as connection:
            connection.exec_driver_sql("""
                CREATE TRIGGER reject_bob_balance
                BEFORE INSERT ON ledger_balances
                WHEN NEW.account = 'bob'
                BEGIN
                    SELECT RAISE(ABORT, 'forced projection failure');
                END
            """)

        self.add_transfer("transfer-1", "alice", "bob", 100)

        before = self.balances()
        with self.assertRaises(Exception):
            self.ledger.rebuild_balance_projection()

        self.assertEqual(self.balances(), before)

    def test_concurrent_rebuilds_are_serialized(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "projection.sqlite"
            database = create_engine(
                f"sqlite:///{path}",
                connect_args={"timeout": 10, "check_same_thread": False},
            )
            try:
                self.create_schema(database)
                ledger = NativeLedgerEngine(database)
                with database.begin() as connection:
                    connection.execute(
                        text("""
                            INSERT INTO ledger_issuances(tx_id, recipient, amount)
                            VALUES ('issue-1', 'alice', '5000')
                        """)
                    )

                barrier = Barrier(2)

                def rebuild():
                    barrier.wait()
                    return ledger.rebuild_balance_projection()

                with ThreadPoolExecutor(max_workers=2) as executor:
                    futures = [
                        executor.submit(rebuild),
                        executor.submit(rebuild),
                    ]
                    results = [future.result(timeout=15) for future in futures]

                self.assertEqual(results[0], results[1])
                self.assertEqual(self.balances(database), {"alice": 5000})
            finally:
                database.dispose()


    def test_actual_os_migration_backfills_operations_and_rebuilds_compensation(self):
        database = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
        )
        try:
            # This fixture has explicit evidence of the legacy amount scale.
            with database.begin() as connection:
                connection.exec_driver_sql("""
                    CREATE TABLE ledger_meta (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    )
                """)
                connection.exec_driver_sql(
                    "INSERT INTO ledger_meta(key, value) VALUES ('native_amount_scale', '2')"
                )
                connection.exec_driver_sql("""
                    CREATE TABLE ledger_transfers (
                        tx_id TEXT PRIMARY KEY,
                        sender TEXT NOT NULL,
                        recipient TEXT NOT NULL,
                        amount TEXT NOT NULL
                    )
                """)
                connection.exec_driver_sql("""
                    CREATE TABLE ledger_issuances (
                        tx_id TEXT PRIMARY KEY,
                        recipient TEXT NOT NULL,
                        amount TEXT NOT NULL
                    )
                """)
                connection.exec_driver_sql("""
                    INSERT INTO ledger_issuances
                    VALUES ('issue-legacy', 'alice', '1000')
                """)
                connection.exec_driver_sql("""
                    INSERT INTO ledger_transfers
                    VALUES ('transfer-legacy', 'alice', 'bob', '300')
                """)

            with database.begin() as connection:
                run_migration(connection)

            with database.connect() as connection:
                operations = connection.execute(text("""
                    SELECT tx_id, operation_type
                    FROM ledger_operations
                    ORDER BY tx_id
                """)).fetchall()
                self.assertEqual(
                    operations,
                    [
                        ("issue-legacy", "ISSUANCE"),
                        ("transfer-legacy", "TRANSFER"),
                    ],
                )

                foreign_keys = connection.exec_driver_sql(
                    "PRAGMA foreign_key_list(ledger_compensations)"
                ).fetchall()
                self.assertTrue(any(
                    row[2] == "ledger_operations"
                    and row[3] == "original_operation_id"
                    and row[4] == "tx_id"
                    for row in foreign_keys
                ))

                compensation_pk = {
                    row[1] for row in connection.exec_driver_sql(
                        "PRAGMA table_info(ledger_compensations)"
                    ).fetchall() if row[5] == 1
                }
                self.assertEqual(
                    compensation_pk, {"compensation_operation_id"}
                )

            ledger = NativeLedgerEngine(database)

            # Seed the current balances corresponding to the legacy transfer.
            with ledger.transaction() as transaction:
                transaction.set_balance("alice", 700)
                transaction.set_balance("bob", 300)

            with ledger.transaction() as transaction:
                transaction.compensate(
                    CompensationRequest(
                        operation_id="comp-legacy",
                        original_operation_id="transfer-legacy",
                        reason="migration test",
                    )
                )

            result = ledger.rebuild_balance_projection()
            self.assertEqual(
                self.balances(database),
                {"alice": 1000, "bob": 0},
            )
            self.assertEqual(result["account_count"], 2)

            # A second compensation for the same original must be rejected.
            with self.assertRaises(Exception):
                with ledger.transaction() as transaction:
                    transaction.compensate(
                        CompensationRequest(
                            operation_id="comp-duplicate",
                            original_operation_id="transfer-legacy",
                            reason="duplicate migration test",
                        )
                    )
        finally:
            database.dispose()


if __name__ == "__main__":
    unittest.main()
