from engines.tandil.knowledge.concept.models import Concept, ConceptItem
from engines.tandil.knowledge.concept.application import ConceptApplication
from engines.tandil.knowledge.concept.contract import (
    MANDATORY_ITEMS,
    OPTIONAL_ITEMS,
)



class FakeEventBus:
    def __init__(self):
        self.events = []

    def emit(self, source, action, entity_type, payload):
        self.events.append({
            "source": source,
            "action": action,
            "entity_type": entity_type,
            "payload": payload,
        })
        return {"success": True}


def test_complete_item():
    concept = Concept()

    concept.set_item(
        ConceptItem(
            item_key="definition",
            base_score=30,
        )
    )

    app = ConceptApplication()

    # جایگزینی موقت EventBus واقعی با Fake
    import engines.tandil.knowledge.concept.application as application_module

    original_get_event_bus = application_module.get_event_bus
    application_module.get_event_bus = lambda: FakeEventBus()

    try:
        result = app.complete_item(
            concept,
            item_key="definition",
            value="A test definition",
            user_id="USER_1",
            difficulty="MEDIUM",
        )

        assert result["success"] is True
        assert result["item_key"] == "definition"
        assert result["completed_by"] == "USER_1"
        assert result["completeness"] == 1

        item = concept.get_item("definition")

        assert item.value == "A test definition"
        assert item.completed_by == "USER_1"
        assert item.completed_at is not None
        assert item.status == "PENDING"

        assert app.history.count == 1
        assert app.history.events[0]["event_type"] == "ITEM_COMPLETED"

        print("ConceptApplication.complete_item: OK")

    finally:
        application_module.get_event_bus = original_get_event_bus


def test_correct_rejected_item():
    concept = Concept()
    concept.set_item(
        ConceptItem(
            item_key="definition",
            base_score=30,
        )
    )

    item = concept.get_item("definition")
    item.value = "Old rejected definition"
    item.status = "REJECTED"

    app = ConceptApplication()

    import engines.tandil.knowledge.concept.application as application_module
    original_get_event_bus = application_module.get_event_bus
    application_module.get_event_bus = lambda: FakeEventBus()

    try:
        result = app.complete_item(
            concept,
            item_key="definition",
            value="Corrected definition",
            user_id="USER_1",
            difficulty="MEDIUM",
        )

        assert result["success"] is True
        assert result["previous_value"] == "Old rejected definition"
        assert result["value"] == "Corrected definition"
        assert item.value == "Corrected definition"
        assert item.status == "PENDING"
        assert item.completed_by == "USER_1"
        assert item.completed_at is not None

        print("ConceptApplication.correct_rejected_item: OK")
    finally:
        application_module.get_event_bus = original_get_event_bus




def test_final_approval_gate():
    expected_keys = set(MANDATORY_ITEMS) | set(OPTIONAL_ITEMS)
    assert len(expected_keys) == 36

    def prepare(rejected_key=None, missing_key=None):
        concept = Concept()
        concept.system.database_id = 1001

        for key in expected_keys:
            if key == missing_key:
                continue
            concept.set_item(
                ConceptItem(item_key=key, value=f"value-{key}")
            )

        reviews = [
            {
                "item_key": key,
                "status": (
                    "REJECTED" if key == rejected_key else "APPROVED"
                ),
            }
            for key in expected_keys
        ]

        app = ConceptApplication()
        app.repository.get_approval_id_for_concept = lambda concept_id: 501
        app.repository.get_latest_item_reviews = lambda approval_id: reviews

        return app, concept

    # حالت اول: یک آیتم ناقص است.
    app, concept = prepare(missing_key="future_development_suggestions")
    assert app._all_items_reviewed_approved(concept) is False
    print("Final gate incomplete item: PASS")

    # حالت دوم: یک آیتم آخرین تصمیم رد دارد.
    app, concept = prepare(rejected_key="definition")
    assert app._all_items_reviewed_approved(concept) is False
    print("Final gate rejected item: PASS")

    # حالت سوم: تمام ۳۶ آیتم تکمیل و تأیید شده‌اند.
    app, concept = prepare()
    assert app._all_items_reviewed_approved(concept) is True
    print("Final gate all approved: PASS")


if __name__ == "__main__":
    test_complete_item()
    test_correct_rejected_item()
    test_final_approval_gate()
    print("APPLICATION COMPLETION TEST: OK")
