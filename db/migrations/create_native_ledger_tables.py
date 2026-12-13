"""Create and migrate persistent native 2FUNC ledger tables."""

def run_migration(connection):
    """Prepare native ledger tables using the caller-owned transaction."""

    tables = {
        "ledger_meta": """
            CREATE TABLE IF NOT EXISTS ledger_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """,
        "ledger_balances": """
            CREATE TABLE IF NOT EXISTS ledger_balances (
                account TEXT PRIMARY KEY,
                amount TEXT NOT NULL CHECK (
                    length(amount) > 0
                    AND amount NOT GLOB '*[^0-9]*'
                )
            )
        """,
        "ledger_transfers": """
            CREATE TABLE IF NOT EXISTS ledger_transfers (
                tx_id TEXT PRIMARY KEY,
                sender TEXT NOT NULL,
                recipient TEXT NOT NULL,
                amount TEXT NOT NULL CHECK (
                    length(amount) > 0
                    AND amount NOT GLOB '*[^0-9]*'
                    AND ltrim(amount, '0') <> ''
                )
            )
        """,
        "ledger_issuances": """
            CREATE TABLE IF NOT EXISTS ledger_issuances (
                tx_id TEXT PRIMARY KEY,
                recipient TEXT NOT NULL,
                amount TEXT NOT NULL CHECK (
                    length(amount) > 0
                    AND amount NOT GLOB '*[^0-9]*'
                    AND ltrim(amount, '0') <> ''
                )
            )
        """,
        "ledger_fee_payments": """
            CREATE TABLE IF NOT EXISTS ledger_fee_payments (
                tx_id TEXT PRIMARY KEY,
                payer TEXT NOT NULL,
                transfer_recipient TEXT NOT NULL,
                fee_recipient TEXT NOT NULL,
                operation_type TEXT NOT NULL,
                resource_units INTEGER NOT NULL,
                fee_drika TEXT NOT NULL CHECK (
                    length(fee_drika) > 0
                    AND fee_drika NOT GLOB '*[^0-9]*'
                ),
                fee_base_units TEXT NOT NULL CHECK (
                    length(fee_base_units) > 0
                    AND fee_base_units NOT GLOB '*[^0-9]*'
                )
            )
        """,
        "ledger_activity_records": """
            CREATE TABLE IF NOT EXISTS ledger_activity_records (
                transaction_id TEXT PRIMARY KEY,
                event_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                amount TEXT NOT NULL,
                currency TEXT NOT NULL,
                transaction_type TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            )
        """,
    }

    for statement in tables.values():
        connection.exec_driver_sql(statement)

    connection.exec_driver_sql("""
        CREATE INDEX IF NOT EXISTS ix_ledger_activity_user_currency
        ON ledger_activity_records (user_id, currency)
    """)

    migrations = {
        "ledger_balances": {
            "columns": ("account", "amount"),
            "numeric": ("amount",),
            "schema": """
                CREATE TABLE {table} (
                    account TEXT PRIMARY KEY,
                    amount TEXT NOT NULL CHECK (
                        length(amount) > 0
                        AND amount NOT GLOB '*[^0-9]*'
                    )
                )
            """,
        },
        "ledger_transfers": {
            "columns": ("tx_id", "sender", "recipient", "amount"),
            "numeric": ("amount",),
            "schema": """
                CREATE TABLE {table} (
                    tx_id TEXT PRIMARY KEY,
                    sender TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    amount TEXT NOT NULL CHECK (
                        length(amount) > 0
                        AND amount NOT GLOB '*[^0-9]*'
                        AND ltrim(amount, '0') <> ''
                    )
                )
            """,
        },
        "ledger_issuances": {
            "columns": ("tx_id", "recipient", "amount"),
            "numeric": ("amount",),
            "schema": """
                CREATE TABLE {table} (
                    tx_id TEXT PRIMARY KEY,
                    recipient TEXT NOT NULL,
                    amount TEXT NOT NULL CHECK (
                        length(amount) > 0
                        AND amount NOT GLOB '*[^0-9]*'
                        AND ltrim(amount, '0') <> ''
                    )
                )
            """,
        },
        "ledger_fee_payments": {
            "columns": (
                "tx_id", "payer", "transfer_recipient",
                "fee_recipient", "operation_type", "resource_units",
                "fee_drika", "fee_base_units",
            ),
            "numeric": ("fee_drika", "fee_base_units"),
            "schema": """
                CREATE TABLE {table} (
                    tx_id TEXT PRIMARY KEY,
                    payer TEXT NOT NULL,
                    transfer_recipient TEXT NOT NULL,
                    fee_recipient TEXT NOT NULL,
                    operation_type TEXT NOT NULL,
                    resource_units INTEGER NOT NULL,
                    fee_drika TEXT NOT NULL CHECK (
                        length(fee_drika) > 0
                        AND fee_drika NOT GLOB '*[^0-9]*'
                    ),
                    fee_base_units TEXT NOT NULL CHECK (
                        length(fee_base_units) > 0
                        AND fee_base_units NOT GLOB '*[^0-9]*'
                    )
                )
            """,
        },
    }

    for table, spec in migrations.items():
        info = connection.exec_driver_sql(
            f"PRAGMA table_info({table})"
        ).fetchall()

        if not info:
            raise RuntimeError(f"native ledger table is missing: {table}")

        declared_types = {
            row[1]: str(row[2]).upper()
            for row in info
        }

        if all(
            declared_types.get(column) == "TEXT"
            for column in spec["numeric"]
        ):
            continue

        temporary = f"{table}__exact_text_migration"
        exists = connection.exec_driver_sql(
            """
            SELECT 1 FROM sqlite_master
            WHERE type = 'table' AND name = ?
            """,
            (temporary,),
        ).fetchone()

        if exists:
            raise RuntimeError(
                f"unfinished ledger migration table exists: {temporary}"
            )

        connection.exec_driver_sql(
            spec["schema"].format(table=temporary)
        )

        columns = spec["columns"]
        column_sql = ", ".join(columns)
        select_parts = [
            f"CAST({column} AS TEXT)"
            if column in spec["numeric"] else column
            for column in columns
        ]

        connection.exec_driver_sql(
            f"""
            INSERT INTO {temporary} ({column_sql})
            SELECT {", ".join(select_parts)} FROM {table}
            """
        )

        connection.exec_driver_sql(f"DROP TABLE {table}")
        connection.exec_driver_sql(
            f"ALTER TABLE {temporary} RENAME TO {table}"
        )



    connection.exec_driver_sql("""
        CREATE TABLE IF NOT EXISTS ledger_idempotency (
            operation_id TEXT PRIMARY KEY,
            request_hash TEXT NOT NULL,
            result_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    connection.exec_driver_sql("""
        CREATE TABLE IF NOT EXISTS ledger_outbox (
            tracking_id TEXT PRIMARY KEY,
            operation_id TEXT NOT NULL,
            destination TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            status TEXT NOT NULL CHECK (
                status IN (
                    'PENDING',
                    'PROCESSING',
                    'COMPLETED',
                    'FAILED'
                )
            ),
            attempts INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_error TEXT,
            UNIQUE (operation_id, destination)
        )
    """)

    connection.exec_driver_sql("""
        CREATE INDEX IF NOT EXISTS
        ix_ledger_outbox_status_created
        ON ledger_outbox (status, created_at)
    """)

    existing_columns = {
        row[1] for row in connection.exec_driver_sql(
            "PRAGMA table_info(ledger_outbox)"
        ).fetchall()
    }
    if "lease_owner" not in existing_columns:
        connection.exec_driver_sql(
            "ALTER TABLE ledger_outbox ADD COLUMN lease_owner TEXT"
        )
    if "lease_expires_at" not in existing_columns:
        connection.exec_driver_sql(
            "ALTER TABLE ledger_outbox ADD COLUMN lease_expires_at TEXT"
        )
    connection.exec_driver_sql("""
        CREATE INDEX IF NOT EXISTS ix_ledger_outbox_status_lease
        ON ledger_outbox (status, lease_expires_at)
    """)

    # AD004: Enforce immutable committed ledger records.
    immutable_tables = (
        "ledger_transfers",
        "ledger_issuances",
        "ledger_fee_payments",
        "ledger_activity_records",
    )

    for table in immutable_tables:
        connection.exec_driver_sql(
            f"""
            CREATE TRIGGER IF NOT EXISTS
            trg_{table}_immutable_update
            BEFORE UPDATE ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'AD004: committed ledger records are immutable');
            END
            """
        )
        connection.exec_driver_sql(
            f"""
            CREATE TRIGGER IF NOT EXISTS
            trg_{table}_immutable_delete
            BEFORE DELETE ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'AD004: committed ledger records are immutable');
            END
            """
        )
