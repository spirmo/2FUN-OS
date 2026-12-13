import unittest
from decimal import Decimal

from platform_core.universal_value.twofunc.converter import TwoFuncConverter
from platform_core.universal_value.twofunc.units import (
    POINT,
    DRIKA,
    SHIR,
    SIGMA_SHIR,
    TWOFUNC,
    DRIK,
)


class TwoFuncConverterTests(unittest.TestCase):
    def setUp(self):
        self.converter = TwoFuncConverter()

    def assert_conversion(self, amount, source, target, expected):
        result = self.converter.convert(
            Decimal(amount), source, target
        )
        self.assertEqual(result.target_amount, Decimal(expected))
        self.assertEqual(result.remainder_amount, Decimal("0"))

    def test_approved_denomination_chain(self):
        cases = (
            ("4", POINT, DRIKA, "1"),
            ("250", DRIKA, SHIR, "1"),
            ("10", SHIR, SIGMA_SHIR, "1"),
            ("2", SIGMA_SHIR, TWOFUNC, "1"),
            ("2000000", TWOFUNC, DRIK, "1"),
        )

        for amount, source, target, expected in cases:
            with self.subTest(source=source, target=target):
                self.assert_conversion(
                    amount, source, target, expected
                )

    def test_complete_point_to_drik_relationship(self):
        self.assert_conversion(
            "40000000000", POINT, DRIK, "1"
        )

    def test_one_drik_equals_two_million_twofunc(self):
        self.assert_conversion(
            "1", DRIK, TWOFUNC, "2000000"
        )

    def test_exact_conversion_has_zero_remainder(self):
        result = self.converter.convert(
            Decimal("20000"), POINT, TWOFUNC
        )
        self.assertEqual(result.target_amount, Decimal("1"))
        self.assertEqual(result.remainder_amount, Decimal("0"))

    def test_conversion_preserves_point_remainder(self):
        result = self.converter.convert(
            Decimal("5"), POINT, DRIKA
        )
        self.assertEqual(result.target_amount, Decimal("1"))
        self.assertEqual(result.remainder_amount, Decimal("1"))

    def test_conversion_preserves_fractional_decimal_remainder(self):
        result = self.converter.convert(
            Decimal("4.5"), POINT, DRIKA
        )
        self.assertEqual(result.target_amount, Decimal("1"))
        self.assertEqual(result.remainder_amount, Decimal("0.5"))

    def test_conversion_preserves_source_unit_remainder(self):
        result = self.converter.convert(
            Decimal("1"), SHIR, SIGMA_SHIR
        )
        self.assertEqual(result.target_amount, Decimal("0"))
        self.assertEqual(result.remainder_amount, Decimal("1"))

    def test_negative_amount_is_rejected(self):
        with self.assertRaises(ValueError):
            self.converter.convert(
                Decimal("-1"), POINT, DRIKA
            )

    def test_unsupported_source_unit_is_rejected(self):
        with self.assertRaises(ValueError):
            self.converter.convert(
                Decimal("1"), "UNKNOWN", DRIKA
            )

    def test_unsupported_target_unit_is_rejected(self):
        with self.assertRaises(ValueError):
            self.converter.convert(
                Decimal("1"), POINT, "UNKNOWN"
            )


if __name__ == "__main__":
    unittest.main()
