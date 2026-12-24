"""Fail-closed reviewer appointment authority.

The injected verifier must validate decisions against a trusted Governance
source. No verifier means no appointment, assignment, or eligibility grant.
"""

from collections.abc import Mapping


class ReviewerAppointmentAuthority:
    def __init__(self, repository, decision_verifier=None):
        self.repository = repository
        self.decision_verifier = decision_verifier

    def _verify(self, decision_ref, decision_type, reviewer_id,
                specialty_domain=None):
        if not callable(self.decision_verifier):
            raise PermissionError("Trusted Governance verifier is unavailable")

        if not all(isinstance(v, str) and v.strip()
                   for v in (decision_ref, decision_type, reviewer_id)):
            raise ValueError("Decision reference, type, and reviewer are required")

        proof = self.decision_verifier(
            decision_ref=decision_ref,
            decision_type=decision_type,
            reviewer_id=reviewer_id,
            specialty_domain=specialty_domain,
        )

        if not isinstance(proof, Mapping):
            raise PermissionError("Invalid Governance decision proof")

        expected = {
            "verified": True,
            "decision_ref": decision_ref,
            "decision_type": decision_type,
            "reviewer_id": reviewer_id,
            "specialty_domain": specialty_domain,
        }
        if any(proof.get(key) != value for key, value in expected.items()):
            raise PermissionError("Governance decision proof mismatch")

    def appoint_reviewer(self, reviewer_id, decision_ref):
        self._verify(
            decision_ref, "REVIEWER_APPOINTMENT", reviewer_id
        )
        return self.repository._persist_verified_appointment(
            reviewer_id, decision_ref
        )

    def assign_specialty(self, reviewer_id, specialty_domain, decision_ref):
        if not isinstance(specialty_domain, str) or not specialty_domain.strip():
            raise ValueError("specialty_domain is required")
        self._verify(
            decision_ref, "REVIEWER_DOMAIN_ASSIGNMENT",
            reviewer_id, specialty_domain
        )
        return self.repository._persist_verified_assignment(
            reviewer_id, specialty_domain, decision_ref
        )

    def grant_eligibility(self, reviewer_id, decision_ref):
        self._verify(
            decision_ref, "REVIEWER_AUTHORITY_ELIGIBILITY", reviewer_id
        )
        self.repository._persist_verified_eligibility(reviewer_id)
