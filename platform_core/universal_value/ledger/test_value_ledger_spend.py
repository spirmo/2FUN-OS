import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from threading import Barrier

from platform_core.universal_value.ledger.value_ledger import ValueLedger


class ValueLedgerSpendTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "uvi_spend_test.sqlite3"

        with sqlite3.connect(self.db_path) as connection:
            connection.execute("""
                CREATE TABLE uvi_ledger_entries (
                    transaction_id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    amount TEXT NOT NULL,
                    currency TEXT NOT NULL,
                    transaction_type TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                )
            """)

        self.ledger = ValueLedger(db_path=self.db_path)
        self.ledger.record(
            transaction_id="seed-001",
            event_id="seed-event-001",
            user_id="ALICE",
            amount=Decimal("10"),
            currency="Drika",
            transaction_type="CREDIT",
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def count_entries(self):
        with sqlite3.connect(self.db_path) as connection:
            return connection.execute(
                "SELECT COUNT(*) FROM uvi_ledger_entries"
            ).fetchone()[0]

    def test_spend_debits_balance_and_records_one_entry(self):
        result = self.ledger.execute_spend(
            operation_id="spend-001",
            user_id="ALICE",
            amount=Decimal("3"),
            currency="Drika",
        )

        self.assertFalse(result["replayed"])
        self.assertTrue(result["transaction_id"])
        self.assertEqual(
            self.ledger.balance("ALICE", "Drika"), Decimal("7")
        )
        self.assertEqual(self.count_entries(), 2)

    def test_replay_after_restart_does_not_debit_twice(self):
        first = self.ledger.execute_spend(
            operation_id="spend-replay-001",
            user_id="ALICE",
            amount=Decimal("3"),
            currency="Drika",
        )
        restarted = ValueLedger(db_path=self.db_path)
        second = restarted.execute_spend(
            operation_id="spend-replay-001",
            user_id="ALICE",
            amount=Decimal("3"),
            currency="Drika",
        )

        self.assertFalse(first["replayed"])
        self.assertTrue(second["replayed"])
        self.assertEqual(first["transaction_id"], second["transaction_id"])
        self.assertEqual(restarted.balance("ALICE", "Drika"), Decimal("7"))
        self.assertEqual(self.count_entries(), 2)

    def test_reusing_operation_id_with_different_amount_is_rejected(self):
        self.ledger.execute_spend(
            operation_id="spend-conflict-001",
            user_id="ALICE",
            amount=Decimal("3"),
            currency="Drika",
        )

        with self.assertRaisesRegex(ValueError, "different spend details"):
            self.ledger.execute_spend(
                operation_id="spend-conflict-001",
                user_id="ALICE",
                amount=Decimal("4"),
                currency="Drika",
            )

        self.assertEqual(
            self.ledger.balance("ALICE", "Drika"), Decimal("7")
        )
        self.assertEqual(self.count_entries(), 2)

    def test_insufficient_balance_does_not_write(self):
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            self.ledger.execute_spend(
                operation_id="spend-insufficient-001",
                user_id="ALICE",
                amount=Decimal("11"),
                currency="Drika",
            )

        self.assertEqual(
            self.ledger.balance("ALICE", "Drika"), Decimal("10")
        )
        self.assertEqual(self.count_entries(), 1)

    def test_invalid_amounts_are_rejected_without_writes(self):
        for invalid_amount in ("0", "-1", "NaN", "Infinity", "not-a-number"):
            with self.subTest(amount=invalid_amount):
                with self.assertRaises(ValueError):
                    self.ledger.execute_spend(
                        operation_id=f"invalid-{invalid_amount}",
                        user_id="ALICE",
                        amount=invalid_amount,
                        currency="Drika",
                    )

        self.assertEqual(
            self.ledger.balance("ALICE", "Drika"), Decimal("10")
        )
        self.assertEqual(self.count_entries(), 1)

    def test_point_and_legacy_xp_cannot_be_spent(self):
        for unit in ("POINT", "XP"):
            with self.subTest(unit=unit):
                with self.assertRaisesRegex(ValueError, "cannot be spent"):
                    self.ledger.execute_spend(
                        operation_id=f"spend-{unit.lower()}",
                        user_id="ALICE",
                        amount=Decimal("1"),
                        currency=unit,
                    )

        self.assertEqual(self.count_entries(), 1)

    def test_existing_non_spend_event_id_cannot_be_reused(self):
        with self.assertRaisesRegex(ValueError, "different spend details"):
            self.ledger.execute_spend(
                operation_id="seed-event-001",
                user_id="ALICE",
                amount=Decimal("1"),
                currency="Drika",
            )

        self.assertEqual(
            self.ledger.balance("ALICE", "Drika"), Decimal("10")
        )
        self.assertEqual(self.count_entries(), 1)

    def test_concurrent_spends_cannot_overdraw_balance(self):
        barrier = Barrier(2)

        def attempt(operation_id):
            ledger = ValueLedger(db_path=self.db_path)
            barrier.wait()
            try:
                ledger.execute_spend(
                    operation_id=operation_id,
                    user_id="ALICE",
                    amount=Decimal("7"),
                    currency="Drika",
                )
                return "success"
            except ValueError as exc:
                if "Insufficient" in str(exc):
                    return "insufficient"
                raise

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(
                attempt, ("concurrent-spend-1", "concurrent-spend-2")
            ))

        self.assertEqual(outcomes.count("success"), 1)
        self.assertEqual(outcomes.count("insufficient"), 1)
        self.assertEqual(
            self.ledger.balance("ALICE", "Drika"), Decimal("3")
        )
        self.assertEqual(self.count_entries(), 2)


if __name__ == "__main__":
    unittest.main()
