import asyncio
import unittest
from unittest.mock import Mock, patch

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import StaticPool

from db.migrations import run_migrations
from db.migrations import create_native_ledger_tables
from db.migrations import create_concept_version_architecture


class DatabaseMigrationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

    def tearDown(self):
        self.engine.dispose()

    def test_core_migrations_run_without_finance(self):
        with patch.dict("sys.modules", {"financial_core": None}):
            run_migrations(self.engine, include_finance=False)

        tables = set(inspect(self.engine).get_table_names())

        self.assertIn("ledger_meta", tables)
        self.assertIn("uvi_ledger_entries", tables)
        self.assertNotIn("release_stage_state", tables)
        self.assertNotIn("daily_point_settlements", tables)

    def test_central_migrations_create_required_tables(self):
        run_migrations(self.engine)

        tables = set(inspect(self.engine).get_table_names())

        expected = {
            "release_stage_state",
            "release_issuance_records",
            "ledger_meta",
            "ledger_balances",
            "ledger_transfers",
            "ledger_issuances",
            "ledger_fee_payments",
            "daily_point_settlements",
            "daily_settlement_choices",
            "daily_settlement_intents",
            "daily_point_remainders",
            "uvi_ledger_entries",
            "uvi_transfer_operations",
        }
        self.assertTrue(expected.issubset(tables))

        daily_columns = {
            column["name"]
            for column in inspect(self.engine).get_columns(
                "daily_point_settlements"
            )
        }
        self.assertTrue({
            "user_id",
            "operational_date",
            "daily_points",
            "carry_in_points",
            "drika_amount",
            "remainder_points",
            "created_at_utc",
        }.issubset(daily_columns))

    def test_rerun_is_idempotent_and_preserves_existing_data(self):
        run_migrations(self.engine)

        with self.engine.begin() as connection:
            connection.execute(
                text("""
                    UPDATE release_stage_state
                    SET issued_amount = '123'
                    WHERE stage_number = 1
                """)
            )

        run_migrations(self.engine)

        with self.engine.connect() as connection:
            stage_count = connection.execute(
                text("SELECT COUNT(*) FROM release_stage_state")
            ).scalar_one()

            issued_amount = connection.execute(
                text("""
                    SELECT issued_amount
                    FROM release_stage_state
                    WHERE stage_number = 1
                """)
            ).scalar_one()

        self.assertEqual(stage_count, 10)
        self.assertEqual(str(issued_amount), "123")

    def test_central_migration_failure_rolls_back_transaction(self):
        from db.migrations import create_uvi_ledger_tables

        with patch.object(
            create_uvi_ledger_tables,
            "run_migration",
            side_effect=RuntimeError("migration failure test"),
        ):
            with self.assertRaisesRegex(RuntimeError, "migration failure test"):
                run_migrations(self.engine)

        tables = set(inspect(self.engine).get_table_names())

        self.assertNotIn("release_stage_state", tables)
        self.assertNotIn("ledger_meta", tables)
        self.assertNotIn("daily_point_settlements", tables)
        self.assertNotIn("uvi_ledger_entries", tables)

    def test_concept_migration_can_run_repeatedly(self):
        with self.engine.begin() as connection:
            create_concept_version_architecture.run(connection)

        with self.engine.begin() as connection:
            create_concept_version_architecture.run(connection)

        tables = set(inspect(self.engine).get_table_names())

        expected = {
            "concepts_v2",
            "concept_versions",
            "concept_version_history",
            "concept_approval_queue_v2",
        }
        self.assertTrue(expected.issubset(tables))

    def test_application_startup_runs_migrations_in_order(self):
        import app.main as main

        calls = Mock()

        with (
            patch.object(main, "run_migrations") as central,
            patch.object(main, "run_concept_migration") as concept,
        ):
            calls.attach_mock(central, "central")
            calls.attach_mock(concept, "concept")

            asyncio.run(main.startup())

        self.assertEqual(
            calls.mock_calls,
            [
                unittest.mock.call.central(include_finance=False),
                unittest.mock.call.concept(),
            ],
        )



    def test_native_amount_scale_marker_is_stable_on_empty_ledger(self):
        with self.engine.begin() as connection:
            create_native_ledger_tables.run_migration(connection)

        with self.engine.begin() as connection:
            create_native_ledger_tables.run_migration(connection)

        with self.engine.connect() as connection:
            marker = connection.exec_driver_sql(
                "SELECT value FROM ledger_meta WHERE key = 'native_amount_scale'"
            ).scalar_one()

        self.assertEqual(marker, "2")

    def test_populated_unmarked_ledger_fails_closed_and_rolls_back(self):
        with self.engine.begin() as connection:
            create_native_ledger_tables.run_migration(connection)

        with self.engine.begin() as connection:
            connection.exec_driver_sql(
                "DELETE FROM ledger_meta WHERE key = 'native_amount_scale'"
            )
            connection.exec_driver_sql(
                "INSERT INTO ledger_balances(account, amount) VALUES (?, ?)",
                ("scale-test-account", "7"),
            )

        with self.assertRaisesRegex(RuntimeError, "scale is unknown"):
            with self.engine.begin() as connection:
                create_native_ledger_tables.run_migration(connection)

        with self.engine.connect() as connection:
            amount = connection.exec_driver_sql(
                "SELECT amount FROM ledger_balances WHERE account = ?",
                ("scale-test-account",),
            ).scalar_one()
            marker_count = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM ledger_meta WHERE key = 'native_amount_scale'"
            ).scalar_one()

        self.assertEqual(amount, "7")
        self.assertEqual(marker_count, 0)

if __name__ == "__main__":
    unittest.main()
