def run_migration(connection):

        connection.exec_driver_sql("""
            CREATE TABLE IF NOT EXISTS uvi_transfer_operations (
                operation_id TEXT PRIMARY KEY,
                source_user_id TEXT NOT NULL,
                destination_user_id TEXT NOT NULL,
                amount TEXT NOT NULL,
                currency TEXT NOT NULL,
                debit_transaction_id TEXT NOT NULL UNIQUE,
                credit_transaction_id TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE IF NOT EXISTS uvi_ledger_entries (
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
        connection.exec_driver_sql("""
            CREATE INDEX IF NOT EXISTS ix_uvi_ledger_user_currency
            ON uvi_ledger_entries (user_id, currency)
        """)
        connection.exec_driver_sql("""
            CREATE INDEX IF NOT EXISTS ix_uvi_ledger_event_id
            ON uvi_ledger_entries (event_id)
        """)

        # Preserve legacy activity history in the canonical Native Ledger.
        connection.exec_driver_sql("""
            INSERT OR IGNORE INTO ledger_activity_records (
                transaction_id, event_id, user_id, amount,
                currency, transaction_type, timestamp, metadata_json
            )
            SELECT
                transaction_id, event_id, user_id, amount,
                currency, transaction_type, timestamp, metadata_json
            FROM uvi_ledger_entries
        """)

        # A duplicate ID is acceptable only when every stored field matches.
        conflict = connection.exec_driver_sql("""
            SELECT s.transaction_id
            FROM uvi_ledger_entries AS s
            JOIN ledger_activity_records AS t
              ON t.transaction_id = s.transaction_id
            WHERE
                t.event_id IS NOT s.event_id
                OR t.user_id IS NOT s.user_id
                OR t.amount IS NOT s.amount
                OR t.currency IS NOT s.currency
                OR t.transaction_type IS NOT s.transaction_type
                OR t.timestamp IS NOT s.timestamp
                OR t.metadata_json IS NOT s.metadata_json
            LIMIT 1
        """).fetchone()

        if conflict is not None:
            raise RuntimeError(
                "conflicting Activity Record transaction_id: "
                f"{conflict[0]}"
            )

        missing = connection.exec_driver_sql("""
            SELECT s.transaction_id
            FROM uvi_ledger_entries AS s
            LEFT JOIN ledger_activity_records AS t
              ON t.transaction_id = s.transaction_id
            WHERE t.transaction_id IS NULL
            LIMIT 1
        """).fetchone()

        if missing is not None:
            raise RuntimeError(
                "Activity Record migration left an unmigrated record: "
                f"{missing[0]}"
            )


def run():
    from db.database import engine
    with engine.begin() as connection:
        run_migration(connection)
