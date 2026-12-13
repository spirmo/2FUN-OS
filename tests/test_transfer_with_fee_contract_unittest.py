import unittest
from dataclasses import FrozenInstanceError

from platform_core.native_ledger.contracts import TransferWithFeeRequest


class TransferWithFeeRequestTests(unittest.TestCase):
    def valid_request(self, **overrides):
        values = {
            "operation_id": "op-001",
            "sender": "alice",
            "recipient": "bob",
            "amount_base_units": 100,
            "fee_recipient": "network",
            "fee_drika": 0,
            "fee_base_units": 0,
            "operation_type": "TRANSFER",
            "resource_units": 0,
        }
        values.update(overrides)
        return TransferWithFeeRequest(**values)

    def test_accepts_valid_request_including_zero_fee(self):
        request = self.valid_request()
        self.assertEqual(request.operation_id, "op-001")
        self.assertEqual(request.amount_base_units, 100)
        self.assertEqual(request.fee_drika, 0)
        self.assertEqual(request.fee_base_units, 0)
        self.assertEqual(request.resource_units, 0)

    def test_rejects_empty_text_fields(self):
        for field in (
            "operation_id", "sender", "recipient",
            "fee_recipient", "operation_type",
        ):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    self.valid_request(**{field: " "})

    def test_transfer_amount_must_be_positive_integer(self):
        for value in (0, -1, 1.5, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.valid_request(amount_base_units=value)

    def test_fee_amounts_must_be_non_negative_integers(self):
        for field in ("fee_drika", "fee_base_units"):
            for value in (-1, 1.5, True):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        self.valid_request(**{field: value})

    def test_resource_units_must_be_non_negative_integer(self):
        for value in (-1, 1.5, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.valid_request(resource_units=value)

    def test_rejects_same_sender_and_recipient(self):
        with self.assertRaises(ValueError):
            self.valid_request(recipient="alice")

    def test_rejects_fee_recipient_equal_to_transfer_party(self):
        for value in ("alice", "bob"):
            with self.subTest(fee_recipient=value):
                with self.assertRaises(ValueError):
                    self.valid_request(fee_recipient=value)

    def test_request_is_immutable(self):
        request = self.valid_request()
        with self.assertRaises(FrozenInstanceError):
            request.amount_base_units = 200


if __name__ == "__main__":
    unittest.main()
