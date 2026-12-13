# db/migrations/__init__.py


def run_migrations(engine=None):
    """
    اجرای همه migrationهای موجود به ترتیب.
    """
    print("🚀 Running all migrations...")

    if engine is None:
        from db.database import engine
    from . import create_uvi_ledger_tables
    from . import create_native_ledger_tables
    from financial_core.twofunc.migrations import (
        create_twofunc_release_state,
        create_daily_settlement_tables,
    )


    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN")
        create_twofunc_release_state.run_migration(connection)
        create_native_ledger_tables.run_migration(connection)
        create_daily_settlement_tables.run_migration(connection)
        create_uvi_ledger_tables.run_migration(connection)

    print("✅ All migrations completed.")
