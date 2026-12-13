import unittest
from dataclasses import FrozenInstanceError
from decimal import Decimal

from platform_core.native_ledger.contracts import (
    IssueRequest,
    IssuanceRecord,
    TransferRequest,
    TransferRecord,
    FeePaymentRequest,
    FeePaymentRecord,
)


class NativeLedgerContractsTests(unittest.TestCase):

    def setUp(self):
        self.valid_models = [
            (IssueRequest, {
                "tx_id": "tx-001",
                "recipient": "account-a",
                "amount_drika": Decimal("10"),
            }),
            (IssuanceRecord, {
                "tx_id": "tx-001",
                "recipient": "account-a",
                "amount_drika": Decimal("10"),
            }),
            (TransferRequest, {
                "tx_id": "tx-002",
                "sender": "account-a",
                "recipient": "account-b",
                "amount_drika": Decimal("10"),
            }),
            (TransferRecord, {
                "tx_id": "tx-002",
                "sender": "account-a",
                "recipient": "account-b",
                "amount_drika": Decimal("10"),
            }),
            (FeePaymentRequest, {
                "tx_id": "tx-003",
                "payer": "account-a",
                "transfer_recipient": "account-b",
                "fee_recipient": "account-c",
                "operation_type": "transfer",
                "resource_units": 5,
                "fee_drika": Decimal("1"),
            }),
            (FeePaymentRecord, {
                "tx_id": "tx-003",
                "payer": "account-a",
                "transfer_recipient": "account-b",
                "fee_recipient": "account-c",
                "operation_type": "transfer",
                "resource_units": 5,
                "fee_drika": Decimal("1"),
            }),
        ]

    def test_all_models_accept_valid_values(self):
        for model, values in self.valid_models:
            with self.subTest(model=model.__name__):
                instance = model(**values)
                self.assertIsNotNone(instance)

    def test_empty_text_fields_are_rejected(self):
        for model, values in self.valid_models:
            text_fields = [
                key for key, value in values.items()
                if isinstance(value, str)
            ]
            for field in text_fields:
                for invalid in ("", "   ", None, 123):
                    changed = dict(values)
                    changed[field] = invalid
                    with self.subTest(
                        model=model.__name__,
                        field=field,
                        invalid=invalid,
                    ):
                        with self.assertRaises(ValueError):
                            model(**changed)

    def test_invalid_decimal_values_are_rejected(self):
        invalid_values = [
            Decimal("0"),
            Decimal("-1"),
            Decimal("NaN"),
            Decimal("Infinity"),
            Decimal("-Infinity"),
            1.5,
            1,
            "10",
            None,
        ]

        for model, values in self.valid_models:
            amount_field = (
                "fee_drika"
                if "fee_drika" in values
                else "amount_drika"
            )
            for invalid in invalid_values:
                changed = dict(values)
                changed[amount_field] = invalid
                with self.subTest(
                    model=model.__name__,
                    field=amount_field,
                    invalid=invalid,
                ):
                    with self.assertRaises(ValueError):
                        model(**changed)

    def test_transfer_rejects_same_sender_and_recipient(self):
        for model, values in (
            (TransferRequest, self.valid_models[2][1]),
            (TransferRecord, self.valid_models[3][1]),
        ):
            changed = dict(values)
            changed["recipient"] = changed["sender"]
            with self.subTest(model=model.__name__):
                with self.assertRaises(ValueError):
                    model(**changed)

    def test_fee_resource_units_must_be_positive_integer(self):
        invalid_values = [
            0, -1, True, False, 1.5, "5", None
        ]

        for model, values in (
            (FeePaymentRequest, self.valid_models[4][1]),
            (FeePaymentRecord, self.valid_models[5][1]),
        ):
            for invalid in invalid_values:
                changed = dict(values)
                changed["resource_units"] = invalid
                with self.subTest(
                    model=model.__name__,
                    invalid=invalid,
                ):
                    with self.assertRaises(ValueError):
                        model(**changed)

    def test_all_models_are_immutable(self):
        for model, values in self.valid_models:
            instance = model(**values)
            first_field = next(iter(values))
            with self.subTest(model=model.__name__):
                with self.assertRaises(FrozenInstanceError):
                    setattr(instance, first_field, "modified")


if __name__ == "__main__":
    unittest.main()


class ActivityRecordContractTests(unittest.TestCase):
    def setUp(self):
        from decimal import Decimal
        from platform_core.native_ledger.contracts import (
            ActivityRecordRequest,
            ActivityRecord,
        )
        self.Decimal = Decimal
        self.Request = ActivityRecordRequest
        self.Record = ActivityRecord

    def valid_values(self):
        return {
            "transaction_id": "activity-tx-001",
            "event_id": "event-001",
            "user_id": "user-001",
            "amount": self.Decimal("12.5"),
            "currency": "POINT",
            "transaction_type": "EARN",
            "timestamp": "2026-12-10T12:00:00+00:00",
            "metadata_json": '{"value_flow":"POINT_TO_2FUNC"}',
        }

    def test_request_and_record_accept_valid_values(self):
        values = self.valid_values()
        self.assertEqual(self.Request(**values), self.Request(**values))
        self.assertEqual(self.Record(**values), self.Record(**values))

    def test_negative_amount_is_rejected(self):
        for model in (self.Request, self.Record):
            values = self.valid_values()
            values["amount"] = self.Decimal("-0.01")
            with self.subTest(model=model.__name__):
                with self.assertRaises(ValueError):
                    model(**values)

    def test_non_finite_amount_is_rejected(self):
        for amount in (
            self.Decimal("NaN"),
            self.Decimal("Infinity"),
            self.Decimal("-Infinity"),
        ):
            for model in (self.Request, self.Record):
                values = self.valid_values()
                values["amount"] = amount
                with self.subTest(model=model.__name__, amount=amount):
                    with self.assertRaises(ValueError):
                        model(**values)

    def test_non_decimal_amount_is_rejected(self):
        for model in (self.Request, self.Record):
            values = self.valid_values()
            values["amount"] = 1
            with self.subTest(model=model.__name__):
                with self.assertRaises(ValueError):
                    model(**values)

    def test_empty_text_fields_are_rejected(self):
        for model in (self.Request, self.Record):
            for field in self.valid_values():
                if field == "amount":
                    continue
                values = self.valid_values()
                values[field] = " "
                with self.subTest(model=model.__name__, field=field):
                    with self.assertRaises(ValueError):
                        model(**values)

    def test_records_are_immutable(self):
        from dataclasses import FrozenInstanceError

        for model in (self.Request, self.Record):
            instance = model(**self.valid_values())
            with self.subTest(model=model.__name__):
                with self.assertRaises(FrozenInstanceError):
                    instance.user_id = "changed"


class CompensationContractTests(unittest.TestCase):
    def setUp(self):
        from dataclasses import FrozenInstanceError
        from platform_core.native_ledger.contracts import (
            CompensationRequest,
            CompensationRecord,
        )
        self.Request = CompensationRequest
        self.Record = CompensationRecord
        self.FrozenInstanceError = FrozenInstanceError

    def request_values(self):
        return {
            "operation_id": "comp-001",
            "original_operation_id": "transfer-001",
            "reason": "Correction of original transfer",
        }

    def ordinary_record_values(self):
        return {
            **self.request_values(),
            "original_operation_type": "TRANSFER",
            "sender": "account-a",
            "recipient": "account-b",
            "amount_base_units": 100,
            "fee_recipient": None,
            "fee_drika": 0,
            "fee_base_units": 0,
            "fee_operation_type": None,
            "resource_units": 0,
            "sender_balance_after": 500,
            "recipient_balance_after": 300,
            "fee_recipient_balance_after": None,
        }

    def fee_record_values(self):
        return {
            **self.request_values(),
            "original_operation_type": "TRANSFER",
            "sender": "account-a",
            "recipient": "account-b",
            "amount_base_units": 100,
            "fee_recipient": "account-c",
            "fee_drika": 2,
            "fee_base_units": 20,
            "fee_operation_type": "TRANSFER",
            "resource_units": 5,
            "sender_balance_after": 520,
            "recipient_balance_after": 300,
            "fee_recipient_balance_after": 80,
        }

    def test_valid_request_and_records(self):
        self.assertIsNotNone(self.Request(**self.request_values()))
        self.assertIsNotNone(self.Record(**self.ordinary_record_values()))
        self.assertIsNotNone(self.Record(**self.fee_record_values()))

    def test_empty_text_fields_are_rejected(self):
        for model, values in (
            (self.Request, self.request_values()),
            (self.Record, self.ordinary_record_values()),
        ):
            for field, value in values.items():
                if isinstance(value, str):
                    changed = dict(values)
                    changed[field] = " "
                    with self.subTest(model=model.__name__, field=field):
                        with self.assertRaises(ValueError):
                            model(**changed)

    def test_same_operation_ids_are_rejected(self):
        for model, values in (
            (self.Request, self.request_values()),
            (self.Record, self.ordinary_record_values()),
        ):
            changed = dict(values)
            changed["original_operation_id"] = changed["operation_id"]
            with self.subTest(model=model.__name__):
                with self.assertRaises(ValueError):
                    model(**changed)

    def test_invalid_amounts_and_balances_are_rejected(self):
        for field in (
            "amount_base_units",
            "fee_drika",
            "fee_base_units",
            "resource_units",
            "sender_balance_after",
            "recipient_balance_after",
        ):
            for invalid in (-1, True, 1.5):
                values = self.ordinary_record_values()
                values[field] = invalid
                with self.subTest(field=field, invalid=invalid):
                    with self.assertRaises(ValueError):
                        self.Record(**values)

    def test_fee_details_must_be_complete(self):
        values = self.ordinary_record_values()
        values["fee_recipient"] = "account-c"
        with self.assertRaises(ValueError):
            self.Record(**values)

        values = self.fee_record_values()
        values["fee_recipient_balance_after"] = None
        with self.assertRaises(ValueError):
            self.Record(**values)

    def test_fee_recipient_must_be_distinct(self):
        for account in ("account-a", "account-b"):
            values = self.fee_record_values()
            values["fee_recipient"] = account
            with self.subTest(account=account):
                with self.assertRaises(ValueError):
                    self.Record(**values)

    def test_models_are_immutable(self):
        request = self.Request(**self.request_values())
        record = self.Record(**self.ordinary_record_values())

        with self.assertRaises(self.FrozenInstanceError):
            request.reason = "changed"

        with self.assertRaises(self.FrozenInstanceError):
            record.amount_base_units = 999

    def test_transaction_protocol_exposes_compensation(self):
        from platform_core.native_ledger.contracts import LedgerTransaction

        self.assertTrue(callable(getattr(LedgerTransaction, "compensate", None)))

