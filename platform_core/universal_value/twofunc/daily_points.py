
"""Read validated daily POINT earnings through the Native Ledger API."""

import json
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from db.database import DB_PATH
from platform_core.native_ledger.engine import NativeLedgerEngine


def validated_daily_points(
    user_id: str,
    operational_date: date,
    db_path: str | Path | None = None,
    connection=None,
) -> Decimal:
    """Return validated POINT earnings for one UTC day; fail closed."""
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id is required")

    if connection is not None:
        raise ValueError(
            "Direct database connections are unsupported; use db_path"
        )

    path = str(Path(db_path) if db_path is not None else DB_PATH)

    start = datetime.combine(
        operational_date, time.min, tzinfo=timezone.utc
    ).isoformat()
    end = datetime.combine(
        operational_date + timedelta(days=1),
        time.min,
        tzinfo=timezone.utc,
    ).isoformat()

    engine = NativeLedgerEngine.for_database_path(path)

    try:
        with engine.transaction(immediate=False) as ledger_transaction:
            records = ledger_transaction.list_activity_records(user_id)

        total = Decimal("0")
        seen = set()

        for record in sorted(
            records,
            key=lambda item: (item.timestamp, item.transaction_id),
        ):
            if record.transaction_id in seen:
                continue
            seen.add(record.transaction_id)

            if record.currency != "POINT":
                continue
            if record.transaction_type != "EARN":
                continue
            if not start <= record.timestamp < end:
                continue

            metadata = json.loads(record.metadata_json or "{}")

            if metadata.get("value_flow") != "POINT_TO_2FUNC":
                continue
            if metadata.get("activity_validated") is not True:
                continue
            if metadata.get("fraud_invalidated") is True:
                continue

            value = Decimal(record.amount)

            if not value.is_finite() or value < 0:
                raise ValueError("Invalid POINT amount in Native Ledger")

            total += value

        return total

    finally:
        engine.close()
