import unittest
import sys
from pathlib import Path
from types import SimpleNamespace

API_ROOT = Path(__file__).resolve().parents[1] / "backend" / "platform_api"
sys.path.insert(0, str(API_ROOT))

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.platform_api.app.auth.dependencies import get_current_user
from backend.platform_api.app.governance.reviewer_routes import (
    router as reviewer_router,
    get_reviewer_authority,
)
from backend.platform_api.app.concepts.routes import router as concepts_router


class FakeAuthority:
    def __init__(self, authorized=False):
        self.authorized = authorized
        self.recorded = None

    def can_review(self, reviewer_id, specialty_domain):
        return self.authorized

    def get_review_history(self, reviewer_id, limit=100):
        return []

    def get_authority_metrics(self, reviewer_id):
        return {"authority_status": "DISABLED"}

    def record_decision(self, **kwargs):
        self.recorded = kwargs
        if not self.authorized:
            raise PermissionError("Reviewer authority is DISABLED or invalid")
        return 9


class ReviewerAuthorityAPITests(unittest.TestCase):
    def setUp(self):
        self.authority = FakeAuthority()
        self.app = FastAPI()
        self.app.include_router(reviewer_router)
        self.app.include_router(concepts_router)

        self.app.dependency_overrides[get_current_user] = (
            lambda: SimpleNamespace(id=42)
        )
        self.app.dependency_overrides[get_reviewer_authority] = (
            lambda: self.authority
        )
        self.client = TestClient(self.app)

    def test_authority_endpoint_uses_authenticated_identity(self):
        response = self.client.get(
            "/governance/reviewers/me/authority",
            params={"specialty_domain": "KNOWLEDGE"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["reviewer_id"], "42")
        self.assertFalse(response.json()["authorized"])

    def test_decisions_endpoint_uses_authenticated_identity(self):
        response = self.client.get(
            "/governance/reviewers/me/decisions"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["reviewer_id"], "42")

    def test_metrics_endpoint_uses_authenticated_identity(self):
        response = self.client.get(
            "/governance/reviewers/me/metrics"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["reviewer_id"], "42")
        self.assertEqual(
            response.json()["metrics"]["authority_status"],
            "DISABLED",
        )

    def test_decision_is_blocked_when_authority_disabled(self):
        response = self.client.post(
            "/governance/reviewers/decisions",
            json={
                "appointment_id": 1,
                "assignment_id": 2,
                "specialty_domain": "KNOWLEDGE",
                "concept_id": "101",
                "concept_code": "C-101",
                "concept_version": "1",
                "item_key": "definition",
                "decision_type": "APPROVED",
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_client_cannot_choose_reviewer_identity(self):
        self.authority.authorized = True

        response = self.client.post(
            "/governance/reviewers/decisions",
            json={
                "reviewer_id": 999,
                "appointment_id": 1,
                "assignment_id": 2,
                "specialty_domain": "KNOWLEDGE",
                "concept_id": "101",
                "concept_code": "C-101",
                "concept_version": "1",
                "item_key": "definition",
                "decision_type": "APPROVED",
                "decision_result": "FORGED",
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.authority.recorded["reviewer_id"], "42")
        self.assertEqual(
            response.json()["reviewer_id"], "42"
        )
        self.assertEqual(
            self.authority.recorded["decision_result"], "APPROVED"
        )

    def test_concept_approval_remains_blocked(self):
        response = self.client.post("/concepts/123/approve")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.json()["detail"]["reason"],
            "REVIEWER_AUTHORITY_DISABLED",
        )

    def test_concept_rejection_remains_blocked(self):
        response = self.client.post("/concepts/123/reject")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.json()["detail"]["reason"],
            "REVIEWER_AUTHORITY_DISABLED",
        )

    def test_reviewer_identity_is_not_available_without_authentication(self):
        self.app.dependency_overrides.pop(get_current_user, None)

        response = self.client.get(
            "/governance/reviewers/me/metrics"
        )

        self.assertIn(response.status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
