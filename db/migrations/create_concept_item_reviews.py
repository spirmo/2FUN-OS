"""Canonical per-item Concept governance review migration."""

from sqlalchemy import text


def run(connection=None):
    if connection is not None:
        _run_migration(connection)
        return

    from db.database import engine
    with engine.begin() as conn:
        _run_migration(conn)


def _run_migration(conn):
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS concept_item_reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            approval_id INTEGER NOT NULL,
            item_key TEXT NOT NULL,
            status TEXT NOT NULL
                CHECK (status IN ('APPROVED', 'REJECTED')),
            reviewer_id TEXT NOT NULL,
            reviewed_at TEXT NOT NULL,
            rejection_reason TEXT,
            FOREIGN KEY (approval_id)
                REFERENCES concept_approval_queue_v2(id)
                ON DELETE RESTRICT,
            CHECK (
                (status = 'REJECTED'
                 AND rejection_reason IS NOT NULL
                 AND length(trim(rejection_reason)) > 0)
                OR
                (status = 'APPROVED' AND rejection_reason IS NULL)
            )
        )
    """))

    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_concept_item_reviews_approval
        ON concept_item_reviews (approval_id)
    """))

    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_concept_item_reviews_status
        ON concept_item_reviews (approval_id, status)
    """))
