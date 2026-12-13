import unittest
from unittest.mock import Mock

from platform_core.universal_value.integrations.event_bus_adapter import (
    UVIEventBusAdapter,
)


class TestUVIEventBusAdapterEventId(unittest.TestCase):
    def setUp(self):
        self.pipeline = Mock()
        self.adapter = UVIEventBusAdapter(
            self.pipeline,
            ledger=Mock(),
            transaction_manager=Mock(),
        )

    def valid_event(self):
        return {
            "event_id": "event-123",
            "event_type": "FIELD_COMPLETED",
            "source": "KNOWLEDGE",
            "target": "user-1",
            "value": {"user_id": "user-1", "base_value": "4"},
        }

    def test_valid_event_id_is_supported(self):
        self.assertTrue(self.adapter.supports(self.valid_event()))

    def test_missing_event_id_is_rejected(self):
        event = self.valid_event()
        event.pop("event_id")
        self.assertFalse(self.adapter.supports(event))
        self.assertIsNone(self.adapter.process(event))
        self.pipeline.calculate.assert_not_called()

    def test_none_event_id_is_rejected(self):
        event = self.valid_event()
        event["event_id"] = None
        self.assertFalse(self.adapter.supports(event))

    def test_empty_event_id_is_rejected(self):
        event = self.valid_event()
        event["event_id"] = "   "
        self.assertFalse(self.adapter.supports(event))

    def test_direct_build_request_rejects_missing_event_id(self):
        event = self.valid_event()
        event.pop("event_id")
        with self.assertRaisesRegex(ValueError, "event_id is required"):
            self.adapter.build_request(event)

    def test_build_request_preserves_valid_event_id(self):
        request = self.adapter.build_request(self.valid_event())
        self.assertEqual(request.event_id, "event-123")


if __name__ == "__main__":
    unittest.main()
