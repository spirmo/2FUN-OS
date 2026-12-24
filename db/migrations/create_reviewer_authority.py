"""Reviewer Authority persistence schema.

Appointments and specialist assignments remain DISABLED until
a trusted Governance Team decision authority is available.
"""

from sqlalchemy import text


def run(connection=None):
    if connection is not None:
        _run_migration(connection)
        return

    from db.database import engine

    with engine.begin() as conn:
        _run_migration(conn)


def _run_migration(conn):
    statements = [
        """
        CREATE TABLE IF NOT EXISTS reviewer_appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reviewer_id TEXT NOT NULL,
            governance_decision_ref TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'DISABLED'
                CHECK (status IN ('DISABLED', 'ACTIVE', 'SUSPENDED', 'REVOKED')),
            appointed_at TEXT,
            expires_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (reviewer_id, governance_decision_ref)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS reviewer_specialty_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER NOT NULL,
            specialty_domain TEXT NOT NULL,
            assignment_decision_ref TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'DISABLED'
                CHECK (status IN ('DISABLED', 'ACTIVE', 'SUSPENDED', 'REVOKED')),
            assigned_at TEXT,
            expires_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (appointment_id, specialty_domain, assignment_decision_ref),
            FOREIGN KEY (appointment_id)
                REFERENCES reviewer_appointments(id)
                ON DELETE RESTRICT
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS reviewer_decision_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reviewer_id TEXT NOT NULL,
            appointment_id INTEGER NOT NULL,
            assignment_id INTEGER NOT NULL,
            concept_id TEXT NOT NULL,
            concept_code TEXT NOT NULL,
            concept_version TEXT NOT NULL,
            item_key TEXT NOT NULL,
            decision_type TEXT NOT NULL
                CHECK (decision_type IN ('APPROVED', 'REJECTED')),
            rejection_reason TEXT,
            decision_result TEXT NOT NULL,
            decided_at TEXT NOT NULL,
            FOREIGN KEY (appointment_id)
                REFERENCES reviewer_appointments(id)
                ON DELETE RESTRICT,
            FOREIGN KEY (assignment_id)
                REFERENCES reviewer_specialty_assignments(id)
                ON DELETE RESTRICT,
            CHECK (
                (decision_type = 'REJECTED'
                 AND rejection_reason IS NOT NULL
                 AND length(trim(rejection_reason)) > 0)
                OR
                (decision_type = 'APPROVED' AND rejection_reason IS NULL)
            )
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS reviewer_authority_metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reviewer_id TEXT NOT NULL UNIQUE,
            total_decisions INTEGER NOT NULL DEFAULT 0
                CHECK (total_decisions >= 0),
            correct_decisions INTEGER NOT NULL DEFAULT 0
                CHECK (correct_decisions >= 0),
            incorrect_decisions INTEGER NOT NULL DEFAULT 0
                CHECK (incorrect_decisions >= 0),
            authority_status TEXT NOT NULL DEFAULT 'DISABLED'
                CHECK (authority_status IN
                    ('DISABLED', 'ELIGIBLE', 'RESTRICTED', 'SUSPENDED')),
            accuracy REAL,
            updated_at TEXT NOT NULL,
            CHECK (correct_decisions + incorrect_decisions <= total_decisions),
            CHECK (accuracy IS NULL OR (accuracy >= 0 AND accuracy <= 1))
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_reviewer_appointments_reviewer
        ON reviewer_appointments (reviewer_id, status)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_reviewer_assignments_domain
        ON reviewer_specialty_assignments (specialty_domain, status)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_reviewer_decisions_reviewer
        ON reviewer_decision_records (reviewer_id, decided_at)
        """,
    ]

    for statement in statements:
        conn.execute(text(statement))
