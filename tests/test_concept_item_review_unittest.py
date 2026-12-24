import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from db.repositories.concept_version_repository import ConceptVersionRepository


class ConceptItemReviewRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.session_factory = sessionmaker(bind=self.engine)

        with self.engine.begin() as connection:
            connection.execute(text("""
                CREATE TABLE concept_item_reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    approval_id INTEGER NOT NULL,
                    item_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reviewer_id TEXT NOT NULL,
                    reviewed_at TEXT NOT NULL,
                    rejection_reason TEXT
                )
            """))
            connection.execute(text("""
                INSERT INTO concept_item_reviews
                    (approval_id, item_key, status, reviewer_id,
                     reviewed_at, rejection_reason)
                VALUES
                    (10, 'definition', 'REJECTED', 'reviewer-1',
                     '2026-01-01T10:00:00', 'Needs correction'),
                    (10, 'scope', 'APPROVED', 'reviewer-2',
                     '2026-01-01T11:00:00', NULL),
                    (10, 'definition', 'APPROVED', 'reviewer-3',
                     '2026-01-01T12:00:00', NULL),
                    (11, 'definition', 'REJECTED', 'reviewer-4',
                     '2026-01-01T13:00:00', 'Different submission')
            """))

        self.session_patch = patch(
            "db.repositories.concept_version_repository.SessionLocal",
            self.session_factory,
        )
        self.session_patch.start()
        self.addCleanup(self.session_patch.stop)
        self.addCleanup(self.engine.dispose)

        self.repository = ConceptVersionRepository()

    def test_history_preserves_all_decisions(self):
        history = self.repository.get_item_reviews(10)
        definition = [r for r in history if r["item_key"] == "definition"]

        self.assertEqual(len(definition), 2)
        self.assertEqual(
            [r["status"] for r in definition],
            ["REJECTED", "APPROVED"],
        )

    def test_latest_decision_is_returned_per_item(self):
        latest = self.repository.get_latest_item_reviews(10)
        decisions = {r["item_key"]: r["status"] for r in latest}

        self.assertEqual(decisions["definition"], "APPROVED")
        self.assertEqual(decisions["scope"], "APPROVED")
        self.assertEqual(len(latest), 2)

    def test_latest_reviews_are_isolated_by_submission(self):
        latest = self.repository.get_latest_item_reviews(11)

        self.assertEqual(len(latest), 1)
        self.assertEqual(latest[0]["status"], "REJECTED")
        self.assertEqual(latest[0]["reviewer_id"], "reviewer-4")



class CompletionRoundPersistenceTests(unittest.TestCase):
    def setUp(self):
        import json

        self.json = json
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.session_factory = sessionmaker(bind=self.engine)

        with self.engine.begin() as connection:
            connection.execute(text("""
                CREATE TABLE concept_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    concept_id INTEGER NOT NULL,
                    concept_code TEXT NOT NULL,
                    version TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    completeness INTEGER DEFAULT 0,
                    UNIQUE(concept_code, version)
                )
            """))
            connection.execute(text("""
                CREATE TABLE concepts_v2 (
                    id INTEGER PRIMARY KEY,
                    concept_code TEXT NOT NULL,
                    current_version TEXT,
                    current_status TEXT,
                    current_completeness INTEGER,
                    updated_at TEXT
                )
            """))
            connection.execute(text("""
                CREATE TABLE concept_approval_queue_v2 (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    concept_id INTEGER,
                    concept_code TEXT,
                    version TEXT NOT NULL,
                    creator_user_code TEXT,
                    source_mobile_id TEXT,
                    payload TEXT NOT NULL,
                    status TEXT DEFAULT 'SUBMITTED',
                    created_at TEXT,
                    UNIQUE(concept_code, version)
                )
            """))

            connection.execute(
                text("""
                    INSERT INTO concept_versions
                    (concept_id, concept_code, version, payload, completeness)
                    VALUES
                    (7, 'CONCEPT-7', '1.0',
                     '{"items":{"definition":"Old definition","scope":"Existing scope"}}',
                     11)
                """)
            )
            connection.execute(
                text("""
                    INSERT INTO concepts_v2
                    (id, concept_code, current_version, current_status,
                     current_completeness)
                    VALUES (7, 'CONCEPT-7', '1.0', 'PUBLISHED', 11)
                """)
            )

        self.session_patch = patch(
            "db.repositories.concept_version_repository.SessionLocal",
            self.session_factory,
        )
        self.session_patch.start()
        self.addCleanup(self.session_patch.stop)
        self.addCleanup(self.engine.dispose)

        self.repository = ConceptVersionRepository()

    def _persist(self, items, completeness=12):
        return self.repository.persist_completion_round(
            concept_id=7,
            concept_code="CONCEPT-7",
            version="1.0",
            creator_user_code="creator-7",
            source_mobile_id="mobile-7",
            payload={
                "concept_code": "CONCEPT-7",
                "concept_id": 7,
                "concept_version": "1.0",
                "submission_type": "COMPLETION_ROUND",
                "submitted_by": "creator-7",
                "items": items,
            },
            completeness=completeness,
        )

    def test_round_persists_updates_and_preserves_existing_items(self):
        result = self._persist({"definition": "Corrected definition"})

        self.assertTrue(result["approval_id"])
        self.assertTrue(result["round_id"])

        with self.engine.connect() as connection:
            row = connection.execute(
                text("""
                    SELECT payload, completeness
                    FROM concept_versions
                    WHERE concept_code = 'CONCEPT-7' AND version = '1.0'
                """)
            ).mappings().one()

            stored = self.json.loads(row["payload"])
            self.assertEqual(
                stored["items"]["definition"], "Corrected definition"
            )
            self.assertEqual(
                stored["items"]["scope"], "Existing scope"
            )
            self.assertEqual(row["completeness"], 12)

            queue = connection.execute(
                text("""
                    SELECT version, payload, status
                    FROM concept_approval_queue_v2
                    WHERE id = :id
                """),
                {"id": result["approval_id"]},
            ).mappings().one()

            queued = self.json.loads(queue["payload"])
            self.assertEqual(queue["status"], "SUBMITTED")
            self.assertIn(":ROUND:", queue["version"])
            self.assertEqual(queued["round_id"], result["round_id"])
            self.assertEqual(
                queued["items"]["definition"], "Corrected definition"
            )

    def test_each_completion_round_gets_a_unique_submission(self):
        first = self._persist({"definition": "First correction"})
        second = self._persist({"scope": "Second correction"})

        self.assertNotEqual(first["round_id"], second["round_id"])
        self.assertNotEqual(first["approval_id"], second["approval_id"])

        with self.engine.connect() as connection:
            count = connection.execute(
                text("""
                    SELECT COUNT(*) FROM concept_approval_queue_v2
                    WHERE concept_code = 'CONCEPT-7'
                """)
            ).scalar_one()
            self.assertEqual(count, 2)

    def test_completion_round_preserves_published_status(self):
        self._persist({"definition": "Corrected definition"})

        with self.engine.connect() as connection:
            row = connection.execute(
                text("""
                    SELECT current_status, current_version
                    FROM concepts_v2 WHERE id = 7
                """)
            ).one()

            self.assertEqual(row.current_status, "PUBLISHED")
            self.assertEqual(row.current_version, "1.0")

    def test_queue_failure_rolls_back_version_payload_update(self):
        with self.engine.begin() as connection:
            connection.execute(text("""
                CREATE TRIGGER reject_completion_round
                BEFORE INSERT ON concept_approval_queue_v2
                BEGIN
                    SELECT RAISE(ABORT, 'forced queue failure');
                END
            """))

        with self.assertRaises(Exception):
            self._persist({"definition": "Must not be saved"})

        with self.engine.connect() as connection:
            row = connection.execute(
                text("""
                    SELECT payload FROM concept_versions
                    WHERE concept_code = 'CONCEPT-7' AND version = '1.0'
                """)
            ).one()

            stored = self.json.loads(row.payload)
            self.assertEqual(
                stored["items"]["definition"], "Old definition"
            )

            count = connection.execute(
                text("SELECT COUNT(*) FROM concept_approval_queue_v2")
            ).scalar_one()
            self.assertEqual(count, 0)




class CompletionRoundEventTests(unittest.TestCase):
    def test_completion_round_emits_event_with_round_and_approval_ids(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from engines.tandil.knowledge.concept.application import ConceptApplication

        class FakeRepository:
            def persist_completion_round(self, **kwargs):
                self.persisted = kwargs
                return {
                    "approval_id": 101,
                    "round_id": "round-test-001",
                }

        application = ConceptApplication.__new__(ConceptApplication)
        application.repository = FakeRepository()
        application.refresh = lambda current: setattr(
            current, "completeness", 33
        )

        concept = SimpleNamespace(
            system=SimpleNamespace(database_id=41, version="1.0"),
            concept_code="CN-TEST",
            status="PUBLISHED",
            completeness=0,
            items={
                "item_a": SimpleNamespace(
                    value=None,
                    status="OPEN",
                    is_system=False,
                )
            },
            has_valid_item_key=lambda key: key == "item_a",
        )

        event_bus = Mock()
        event_bus.emit.return_value = {"accepted": True}

        with patch(
            "engines.tandil.knowledge.concept.application.get_event_bus",
            return_value=event_bus,
        ):
            result = application.submit_completion_round(
                concept,
                user_id="user-1",
                creator_user_code="user-1",
                item_updates={"item_a": "test value"},
            )

        self.assertTrue(result["success"])
        self.assertEqual(result["approval_id"], 101)
        self.assertEqual(result["round_id"], "round-test-001")

        event_bus.emit.assert_called_once_with(
            "KNOWLEDGE",
            "CONCEPT_COMPLETION_ROUND_SUBMITTED",
            "concept",
            {
                "user_id": "user-1",
                "concept_id": 41,
                "concept_code": "CN-TEST",
                "version": "1.0",
                "completeness": 33,
                "approval_id": 101,
                "round_id": "round-test-001",
                "submission_type": "COMPLETION_ROUND",
            },
        )

class CompletionQueueRegressionTests(unittest.TestCase):
    def test_refresh_and_complete_item_never_auto_complete_queue(self):
        from unittest.mock import Mock, patch
        from engines.tandil.knowledge.concept.application import ConceptApplication
        from engines.tandil.knowledge.concept.models import (
            Concept, ConceptItem, ConceptSystemMetadata,
        )

        concept = Concept(
            concept_code="CN-REGRESSION",
            system=ConceptSystemMetadata(
                database_id=41,
                version="1.0",
                status="PUBLISHED",
            ),
            items={"definition": ConceptItem(
                item_key="definition",
                value=None,
                status="NOT_STARTED",
                base_score=10,
            )},
        )

        application = ConceptApplication.__new__(ConceptApplication)
        application.repository = Mock()
        application.completion_repository = Mock()
        application.validator = Mock()
        application.validator.validate.return_value = {"valid": True}
        application.history = Mock()

        with patch(
            "engines.tandil.knowledge.concept.application.get_event_bus"
        ) as get_bus:
            get_bus.return_value.emit.return_value = {"accepted": True}

            application.refresh(concept)
            application.complete_item(
                concept,
                item_key="definition",
                value="Regression test",
                user_id="user-1",
            )

        application.completion_repository.mark_completed.assert_not_called()
        self.assertEqual(concept.status, "PUBLISHED")


if __name__ == "__main__":
    unittest.main()
