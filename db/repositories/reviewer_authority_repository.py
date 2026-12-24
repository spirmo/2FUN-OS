from contextlib import nullcontext
from sqlalchemy import text


class ReviewerAuthorityRepository:
    """
    Persistence access for Reviewer Authority.

    Appointment and specialty assignment activation are intentionally
    not implemented here. They remain DISABLED until a trusted
    Governance Team decision source is available.
    """

    def __init__(self, engine=None):
        if engine is None:
            from db.database import engine as default_engine
            engine = default_engine

        self.engine = engine

    @staticmethod
    def _row_to_dict(row):
        return dict(row._mapping) if row is not None else None

    def get_appointment(self, reviewer_id):
        with self.engine.connect() as conn:
            row = conn.execute(
                text("""
                    SELECT *
                    FROM reviewer_appointments
                    WHERE reviewer_id = :reviewer_id
                    ORDER BY id DESC
                    LIMIT 1
                """),
                {"reviewer_id": reviewer_id},
            ).fetchone()

            return self._row_to_dict(row)

    def list_appointments(self, reviewer_id):
        with self.engine.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT *
                    FROM reviewer_appointments
                    WHERE reviewer_id = :reviewer_id
                    ORDER BY id DESC
                """),
                {"reviewer_id": reviewer_id},
            ).fetchall()

            return [self._row_to_dict(row) for row in rows]

    def list_specialty_assignments(self, reviewer_id, specialty_domain=None):
        query = """
            SELECT a.*
            FROM reviewer_specialty_assignments AS a
            JOIN reviewer_appointments AS p
              ON p.id = a.appointment_id
            WHERE p.reviewer_id = :reviewer_id
        """
        params = {"reviewer_id": reviewer_id}

        if specialty_domain is not None:
            query += " AND a.specialty_domain = :specialty_domain"
            params["specialty_domain"] = specialty_domain

        query += " ORDER BY a.id DESC"

        with self.engine.connect() as conn:
            rows = conn.execute(text(query), params).fetchall()
            return [self._row_to_dict(row) for row in rows]

    def is_reviewer_authorized(self, reviewer_id, specialty_domain):
        """
        True only when appointment, domain assignment, and authority
        metrics all explicitly permit review.

        Missing records and every DISABLED state fail closed.
        """
        with self.engine.connect() as conn:
            row = conn.execute(
                text("""
                    SELECT 1
                    FROM reviewer_appointments AS p
                    JOIN reviewer_specialty_assignments AS a
                      ON a.appointment_id = p.id
                    JOIN reviewer_authority_metrics AS m
                      ON m.reviewer_id = p.reviewer_id
                    WHERE p.reviewer_id = :reviewer_id
                      AND p.status = 'ACTIVE'
                      AND a.status = 'ACTIVE'
                      AND a.specialty_domain = :specialty_domain
                      AND m.authority_status = 'ELIGIBLE'
                    LIMIT 1
                """),
                {
                    "reviewer_id": reviewer_id,
                    "specialty_domain": specialty_domain,
                },
            ).fetchone()

            return row is not None

    def record_decision(
        self,
        reviewer_id,
        appointment_id,
        assignment_id,
        specialty_domain,
        concept_id,
        concept_code,
        concept_version,
        item_key,
        decision_type,
        decision_result,
        rejection_reason=None,
        decided_at=None,
        connection=None,
    ):
        """
        Persist a decision only after checking active appointment,
        active domain assignment, and ELIGIBLE authority.

        This method cannot activate or grant reviewer authority.
        """
        if decision_type not in {"APPROVED", "REJECTED"}:
            raise ValueError("Invalid decision_type")

        if decision_type == "REJECTED" and not rejection_reason:
            raise ValueError("REJECTED decisions require a rejection_reason")

        if decision_type == "APPROVED" and rejection_reason is not None:
            raise ValueError("APPROVED decisions cannot have a rejection_reason")

        transaction = (
            nullcontext(connection)
            if connection is not None
            else self.engine.begin()
        )
        with transaction as conn:
            authorized = conn.execute(
                text("""
                    SELECT 1
                    FROM reviewer_appointments AS p
                    JOIN reviewer_specialty_assignments AS a
                      ON a.appointment_id = p.id
                    JOIN reviewer_authority_metrics AS m
                      ON m.reviewer_id = p.reviewer_id
                    WHERE p.id = :appointment_id
                      AND a.id = :assignment_id
                      AND p.reviewer_id = :reviewer_id
                      AND p.status = 'ACTIVE'
                      AND a.status = 'ACTIVE'
                      AND a.specialty_domain = :specialty_domain
                      AND m.authority_status = 'ELIGIBLE'
                    LIMIT 1
                """),
                {
                    "appointment_id": appointment_id,
                    "assignment_id": assignment_id,
                    "reviewer_id": reviewer_id,
                    "specialty_domain": specialty_domain,
                },
            ).fetchone()

            if authorized is None:
                raise PermissionError("Reviewer authority is DISABLED or invalid")

            result = conn.execute(
                text("""
                    INSERT INTO reviewer_decision_records (
                        reviewer_id,
                        appointment_id,
                        assignment_id,
                        concept_id,
                        concept_code,
                        concept_version,
                        item_key,
                        decision_type,
                        rejection_reason,
                        decision_result,
                        decided_at
                    )
                    VALUES (
                        :reviewer_id,
                        :appointment_id,
                        :assignment_id,
                        :concept_id,
                        :concept_code,
                        :concept_version,
                        :item_key,
                        :decision_type,
                        :rejection_reason,
                        :decision_result,
                        COALESCE(:decided_at, CURRENT_TIMESTAMP)
                    )
                """),
                {
                    "reviewer_id": reviewer_id,
                    "appointment_id": appointment_id,
                    "assignment_id": assignment_id,
                    "concept_id": concept_id,
                    "concept_code": concept_code,
                    "concept_version": concept_version,
                    "item_key": item_key,
                    "decision_type": decision_type,
                    "rejection_reason": rejection_reason,
                    "decision_result": decision_result,
                    "decided_at": decided_at,
                },
            )

            return result.lastrowid

    def list_decisions(self, reviewer_id, limit=100):
        if not isinstance(limit, int) or limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000")

        with self.engine.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT *
                    FROM reviewer_decision_records
                    WHERE reviewer_id = :reviewer_id
                    ORDER BY decided_at DESC, id DESC
                    LIMIT :limit
                """),
                {
                    "reviewer_id": reviewer_id,
                    "limit": limit,
                },
            ).fetchall()

            return [self._row_to_dict(row) for row in rows]

    def get_authority_metrics(self, reviewer_id):
        with self.engine.connect() as conn:
            row = conn.execute(
                text("""
                    SELECT *
                    FROM reviewer_authority_metrics
                    WHERE reviewer_id = :reviewer_id
                    LIMIT 1
                """),
                {"reviewer_id": reviewer_id},
            ).fetchone()

            return self._row_to_dict(row)


    def _persist_verified_appointment(self, reviewer_id, decision_ref):
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                INSERT INTO reviewer_appointments (
                    reviewer_id, governance_decision_ref, status,
                    appointed_at, created_at, updated_at
                ) VALUES (
                    :reviewer_id, :decision_ref, 'ACTIVE',
                    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
            """), {
                "reviewer_id": reviewer_id,
                "decision_ref": decision_ref,
            })
            return result.lastrowid

    def _persist_verified_assignment(
        self, reviewer_id, specialty_domain, decision_ref
    ):
        with self.engine.begin() as conn:
            appointment = conn.execute(text("""
                SELECT id FROM reviewer_appointments
                WHERE reviewer_id = :reviewer_id AND status = 'ACTIVE'
                ORDER BY id DESC LIMIT 1
            """), {"reviewer_id": reviewer_id}).fetchone()

            if appointment is None:
                raise PermissionError("No active reviewer appointment")

            result = conn.execute(text("""
                INSERT INTO reviewer_specialty_assignments (
                    appointment_id, specialty_domain,
                    assignment_decision_ref, status,
                    assigned_at, created_at, updated_at
                ) VALUES (
                    :appointment_id, :domain, :decision_ref, 'ACTIVE',
                    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
            """), {
                "appointment_id": appointment.id,
                "domain": specialty_domain,
                "decision_ref": decision_ref,
            })
            return result.lastrowid

    def _persist_verified_eligibility(self, reviewer_id):
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO reviewer_authority_metrics (
                    reviewer_id, authority_status, updated_at
                ) VALUES (
                    :reviewer_id, 'ELIGIBLE', CURRENT_TIMESTAMP
                )
                ON CONFLICT(reviewer_id) DO UPDATE SET
                    authority_status = 'ELIGIBLE',
                    updated_at = CURRENT_TIMESTAMP
            """), {"reviewer_id": reviewer_id})
