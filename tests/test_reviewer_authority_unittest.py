import unittest

from engines.governance.reviewer_authority import ReviewerAuthority


class FakeRepository:
    def __init__(self):
        self.authorized = False
        self.recorded = None
        self.decisions = [{"decision_type": "APPROVED"}]
        self.metrics = {"authority_status": "DISABLED"}

    def is_reviewer_authorized(self, reviewer_id, specialty_domain):
        return self.authorized

    def record_decision(self, **kwargs):
        self.recorded = kwargs
        return 17

    def list_decisions(self, reviewer_id, limit=100):
        return self.decisions

    def get_authority_metrics(self, reviewer_id):
        return self.metrics


class ReviewerAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeRepository()
        self.service = ReviewerAuthority(self.repository)

    def valid_decision(self):
        return {
            "reviewer_id": 12,
            "appointment_id": 3,
            "assignment_id": 5,
            "specialty_domain": "KNOWLEDGE",
            "concept_id": 101,
            "concept_code": "C-101",
            "concept_version": 2,
            "item_key": "definition",
            "decision_type": "APPROVED",
            "decision_result": "ACCEPTED",
        }

    def test_disabled_reviewer_cannot_review(self):
        self.assertFalse(self.service.can_review(12, "KNOWLEDGE"))

    def test_authorized_reviewer_can_review(self):
        self.repository.authorized = True
        self.assertTrue(self.service.can_review(12, "KNOWLEDGE"))

    def test_require_authority_blocks_disabled_reviewer(self):
        with self.assertRaises(PermissionError):
            self.service.require_review_authority(12, "KNOWLEDGE")

    def test_require_authority_accepts_authorized_reviewer(self):
        self.repository.authorized = True
        self.assertTrue(
            self.service.require_review_authority(12, "KNOWLEDGE")
        )

    def test_record_decision_blocks_disabled_reviewer(self):
        with self.assertRaises(PermissionError):
            self.service.record_decision(**self.valid_decision())

        self.assertIsNone(self.repository.recorded)

    def test_record_decision_delegates_after_authorization(self):
        self.repository.authorized = True
        result = self.service.record_decision(**self.valid_decision())

        self.assertEqual(result, 17)
        self.assertEqual(
            self.repository.recorded["reviewer_id"], 12
        )
        self.assertEqual(
            self.repository.recorded["decision_type"], "APPROVED"
        )

    def test_invalid_decision_type_is_rejected(self):
        data = self.valid_decision()
        data["decision_type"] = "UNKNOWN"

        with self.assertRaises(ValueError):
            self.service.record_decision(**data)

        self.assertIsNone(self.repository.recorded)

    def test_rejection_requires_reason(self):
        data = self.valid_decision()
        data["decision_type"] = "REJECTED"

        with self.assertRaises(ValueError):
            self.service.record_decision(**data)

    def test_approval_rejects_rejection_reason(self):
        data = self.valid_decision()
        data["rejection_reason"] = "Not applicable"

        with self.assertRaises(ValueError):
            self.service.record_decision(**data)

    def test_required_identifiers_are_validated(self):
        data = self.valid_decision()
        data["concept_id"] = None

        with self.assertRaises(ValueError):
            self.service.record_decision(**data)

    def test_review_history_is_delegated(self):
        result = self.service.get_review_history(12, limit=20)

        self.assertEqual(result, self.repository.decisions)

    def test_authority_metrics_are_delegated(self):
        result = self.service.get_authority_metrics(12)

        self.assertEqual(result, self.repository.metrics)


if __name__ == "__main__":
    unittest.main()
