import unittest

from sqlalchemy import create_engine

from db.migrations.create_reviewer_authority import run
from db.repositories.reviewer_authority_repository import ReviewerAuthorityRepository
from engines.governance.reviewer_appointment_authority import (
    ReviewerAppointmentAuthority,
)


class ReviewerAppointmentAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        with self.engine.begin() as connection:
            run(connection)
        self.repository = ReviewerAuthorityRepository(self.engine)

    def tearDown(self):
        self.engine.dispose()

    def verifier(self, **expected):
        return {
            "verified": True,
            "decision_ref": expected["decision_ref"],
            "decision_type": expected["decision_type"],
            "reviewer_id": expected["reviewer_id"],
            "specialty_domain": expected["specialty_domain"],
        }

    def test_missing_verifier_fails_closed_without_database_writes(self):
        authority = ReviewerAppointmentAuthority(self.repository)
        with self.assertRaises(PermissionError):
            authority.appoint_reviewer("reviewer-1", "gov-1")
        self.assertIsNone(self.repository.get_appointment("reviewer-1"))

    def test_mismatched_governance_proof_is_rejected(self):
        def invalid_verifier(**kwargs):
            proof = self.verifier(**kwargs)
            proof["decision_ref"] = "different-ref"
            return proof

        authority = ReviewerAppointmentAuthority(
            self.repository, invalid_verifier
        )
        with self.assertRaises(PermissionError):
            authority.appoint_reviewer("reviewer-1", "gov-1")
        self.assertIsNone(self.repository.get_appointment("reviewer-1"))

    def test_all_three_verified_decisions_are_required_for_authorization(self):
        authority = ReviewerAppointmentAuthority(
            self.repository, self.verifier
        )
        authority.appoint_reviewer("reviewer-1", "gov-appointment")
        authority.assign_specialty(
            "reviewer-1", "concept", "gov-domain"
        )

        self.assertFalse(
            self.repository.is_reviewer_authorized("reviewer-1", "concept")
        )

        authority.grant_eligibility("reviewer-1", "gov-eligibility")
        self.assertTrue(
            self.repository.is_reviewer_authorized("reviewer-1", "concept")
        )

    def test_assignment_without_appointment_is_rejected(self):
        authority = ReviewerAppointmentAuthority(
            self.repository, self.verifier
        )
        with self.assertRaises(PermissionError):
            authority.assign_specialty(
                "reviewer-1", "concept", "gov-domain"
            )


if __name__ == "__main__":
    unittest.main()
