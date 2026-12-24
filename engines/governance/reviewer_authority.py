class ReviewerAuthority:
    """
    Domain service for reviewer eligibility and decision recording.

    This service does not appoint reviewers, assign specialties,
    activate authority, or calculate authority metrics.

    All authorization decisions are delegated to the repository,
    which fails closed unless trusted records explicitly grant
    the required authority.
    """

    def __init__(self, repository=None):
        if repository is None:
            from db.repositories.reviewer_authority_repository import (
                ReviewerAuthorityRepository,
            )
            repository = ReviewerAuthorityRepository()

        self.repository = repository

    @staticmethod
    def _require_identifier(value, field_name):
        if value is None or not str(value).strip():
            raise ValueError(f"{field_name} is required")

    def can_review(self, reviewer_id, specialty_domain):
        self._require_identifier(reviewer_id, "reviewer_id")
        self._require_identifier(specialty_domain, "specialty_domain")

        return self.repository.is_reviewer_authorized(
            reviewer_id=reviewer_id,
            specialty_domain=specialty_domain,
        )

    def require_review_authority(self, reviewer_id, specialty_domain):
        if not self.can_review(reviewer_id, specialty_domain):
            raise PermissionError(
                "Reviewer is not authorized for this specialty domain"
            )

        return True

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
    ):
        self._require_identifier(reviewer_id, "reviewer_id")
        self._require_identifier(specialty_domain, "specialty_domain")
        self._require_identifier(concept_id, "concept_id")
        self._require_identifier(concept_code, "concept_code")
        self._require_identifier(concept_version, "concept_version")
        self._require_identifier(item_key, "item_key")

        if decision_type not in {"APPROVED", "REJECTED"}:
            raise ValueError("decision_type must be APPROVED or REJECTED")

        if decision_type == "REJECTED" and not rejection_reason:
            raise ValueError("REJECTED decisions require a rejection_reason")

        if decision_type == "APPROVED" and rejection_reason is not None:
            raise ValueError(
                "APPROVED decisions cannot have a rejection_reason"
            )

        self.require_review_authority(reviewer_id, specialty_domain)

        return self.repository.record_decision(
            reviewer_id=reviewer_id,
            appointment_id=appointment_id,
            assignment_id=assignment_id,
            specialty_domain=specialty_domain,
            concept_id=concept_id,
            concept_code=concept_code,
            concept_version=concept_version,
            item_key=item_key,
            decision_type=decision_type,
            decision_result=decision_result,
            rejection_reason=rejection_reason,
            decided_at=decided_at,
        )

    def get_review_history(self, reviewer_id, limit=100):
        self._require_identifier(reviewer_id, "reviewer_id")
        return self.repository.list_decisions(reviewer_id, limit=limit)

    def get_authority_metrics(self, reviewer_id):
        self._require_identifier(reviewer_id, "reviewer_id")
        return self.repository.get_authority_metrics(reviewer_id)
