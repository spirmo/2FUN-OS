import unittest
from dataclasses import FrozenInstanceError

from platform_core.native_ledger.value_unit_registry import (
    ValueUnitDefinition,
    ValueUnitRegistry,
    default_value_unit_registry,
)


class ValueUnitRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = default_value_unit_registry()

    def test_drika_is_the_only_canonical_unit(self):
        self.assertEqual(self.registry.canonical_unit_code, "DRIKA")
        drika = self.registry.require("DRIKA")
        self.assertEqual(drika.ratio_numerator, 1)
        self.assertEqual(drika.ratio_denominator, 1)

    def test_approved_denominations_have_exact_integer_ratios(self):
        expected = {
            "2FUNC": 5000,
            "SHIR": 250,
            "SIGMA_SHIR": 2500,
            "DRIK": 10_000_000_000,
        }
        for code, ratio in expected.items():
            with self.subTest(code=code):
                definition = self.registry.require(code)
                self.assertEqual(definition.canonical_unit_code, "DRIKA")
                self.assertEqual(definition.ratio_numerator, ratio)
                self.assertEqual(definition.ratio_denominator, 1)

    def test_registry_does_not_expose_balance_storage(self):
        self.assertFalse(hasattr(self.registry, "balances"))
        self.assertFalse(hasattr(self.registry, "get_balance"))
        self.assertFalse(hasattr(self.registry, "transfer"))

    def test_definitions_are_immutable(self):
        definition = self.registry.require("DRIKA")
        with self.assertRaises(FrozenInstanceError):
            definition.name = "Changed"

    def test_unknown_unit_is_rejected(self):
        with self.assertRaises(KeyError):
            self.registry.require("UNKNOWN")

    def test_duplicate_unit_codes_are_rejected(self):
        definitions = (
            ValueUnitDefinition("DRIKA", "Drika", "DRIKA", 1),
            ValueUnitDefinition("DRIKA", "Duplicate", "DRIKA", 1),
        )
        with self.assertRaises(ValueError):
            ValueUnitRegistry(definitions)

    def test_noncanonical_reference_is_rejected(self):
        definitions = (
            ValueUnitDefinition("DRIKA", "Drika", "DRIKA", 1),
            ValueUnitDefinition("SHIR", "SHIR", "OTHER", 250),
        )
        with self.assertRaises(ValueError):
            ValueUnitRegistry(definitions)

    def test_canonical_unit_is_required(self):
        with self.assertRaises(ValueError):
            ValueUnitRegistry(())

    def test_listing_is_stable_and_read_only(self):
        definitions = self.registry.list_definitions()
        self.assertEqual(
            [item.code for item in definitions],
            sorted(item.code for item in definitions),
        )
        self.assertIsInstance(definitions, tuple)


    def test_inactive_unit_is_rejected(self):
        from datetime import datetime, timezone

        definition = ValueUnitDefinition(
            "TEST", "Test Unit", "DRIKA", 2,
            active=False,
        )
        with self.assertRaises(ValueError):
            definition.validate_for_transaction(
                datetime(2026, 12, 14, tzinfo=timezone.utc)
            )

    def test_wrong_rule_version_is_rejected(self):
        from datetime import datetime, timezone

        definition = ValueUnitDefinition(
            "TEST", "Test Unit", "DRIKA", 2,
            rule_version=2,
        )
        with self.assertRaises(ValueError):
            definition.validate_for_transaction(
                datetime(2026, 12, 14, tzinfo=timezone.utc),
                expected_version=1,
            )

    def test_transaction_before_valid_from_is_rejected(self):
        from datetime import datetime, timezone

        definition = ValueUnitDefinition(
            "TEST", "Test Unit", "DRIKA", 2,
            valid_from=datetime(2026, 12, 14, tzinfo=timezone.utc),
        )
        with self.assertRaises(ValueError):
            definition.validate_for_transaction(
                datetime(2026, 12, 13, tzinfo=timezone.utc)
            )

    def test_validity_interval_boundaries(self):
        from datetime import datetime, timezone

        start = datetime(2026, 12, 14, tzinfo=timezone.utc)
        end = datetime(2026, 12, 15, tzinfo=timezone.utc)
        definition = ValueUnitDefinition(
            "TEST", "Test Unit", "DRIKA", 2,
            valid_from=start,
            valid_until=end,
        )

        # valid_from is inclusive.
        definition.validate_for_transaction(start)

        # valid_until is exclusive.
        with self.assertRaises(ValueError):
            definition.validate_for_transaction(end)


if __name__ == "__main__":
    unittest.main()
