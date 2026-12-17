
"""Immutable metadata registry for Native Ledger value units.

This registry defines denominations and conversion-rule validity metadata.
It does not store balances, perform conversions, or create a separate ledger.
"""

from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import Iterable, Mapping, Optional


@dataclass(frozen=True)
class ValueUnitDefinition:
    code: str
    name: str
    canonical_unit_code: str
    ratio_numerator: int
    ratio_denominator: int = 1
    active: bool = True
    rule_version: int = 1
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None

    def __post_init__(self):
        for field_name in ("code", "name", "canonical_unit_code"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")

        for field_name in (
            "ratio_numerator",
            "ratio_denominator",
            "rule_version",
        ):
            value = getattr(self, field_name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{field_name} must be an integer")

        if self.ratio_numerator <= 0 or self.ratio_denominator <= 0:
            raise ValueError("unit ratio must be positive")

        if self.rule_version <= 0:
            raise ValueError("rule_version must be positive")

        if not isinstance(self.active, bool):
            raise TypeError("active must be a boolean")

        for field_name in ("valid_from", "valid_until"):
            value = getattr(self, field_name)
            if value is not None:
                if not isinstance(value, datetime):
                    raise TypeError(f"{field_name} must be a datetime or None")
                if value.tzinfo is None or value.utcoffset() is None:
                    raise ValueError(f"{field_name} must be timezone-aware")

        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_from >= self.valid_until
        ):
            raise ValueError("valid_from must be earlier than valid_until")

    def validate_for_transaction(
        self,
        transaction_time: datetime,
        expected_version: Optional[int] = None,
    ) -> None:
        if not isinstance(transaction_time, datetime):
            raise TypeError("transaction_time must be a datetime")

        if transaction_time.tzinfo is None or transaction_time.utcoffset() is None:
            raise ValueError("transaction_time must be timezone-aware")

        if expected_version is not None:
            if isinstance(expected_version, bool) or not isinstance(
                expected_version, int
            ):
                raise TypeError("expected_version must be an integer")

        if not self.active:
            raise ValueError(f"value unit is inactive: {self.code}")

        if (
            expected_version is not None
            and expected_version != self.rule_version
        ):
            raise ValueError("conversion rule version mismatch")

        if self.valid_from is not None and transaction_time < self.valid_from:
            raise ValueError("conversion rule is not yet valid")

        if self.valid_until is not None and transaction_time >= self.valid_until:
            raise ValueError("conversion rule has expired")


class ValueUnitRegistry:
    """Read-only registry of denomination definitions; never a balance store."""

    def __init__(
        self,
        definitions: Iterable[ValueUnitDefinition],
        canonical_unit_code: str = "DRIKA",
    ):
        if not isinstance(canonical_unit_code, str) or not canonical_unit_code:
            raise ValueError("canonical_unit_code must be non-empty")

        indexed = {}
        for definition in definitions:
            if not isinstance(definition, ValueUnitDefinition):
                raise TypeError("all definitions must be ValueUnitDefinition")

            if definition.code in indexed:
                raise ValueError(f"duplicate value unit: {definition.code}")

            if definition.canonical_unit_code != canonical_unit_code:
                raise ValueError(
                    f"{definition.code} references an unexpected canonical unit"
                )

            indexed[definition.code] = definition

        canonical = indexed.get(canonical_unit_code)
        if canonical is None:
            raise ValueError("canonical unit definition is required")

        if (
            canonical.ratio_numerator != 1
            or canonical.ratio_denominator != 1
        ):
            raise ValueError("canonical unit ratio must be exactly 1/1")

        self._canonical_unit_code = canonical_unit_code
        self._definitions: Mapping[str, ValueUnitDefinition] = (
            MappingProxyType(indexed)
        )

    @property
    def canonical_unit_code(self) -> str:
        return self._canonical_unit_code

    def get(self, code: str):
        return self._definitions.get(code)

    def require(self, code: str) -> ValueUnitDefinition:
        definition = self.get(code)
        if definition is None:
            raise KeyError(f"unknown value unit: {code}")
        return definition

    def require_for_transaction(
        self,
        code: str,
        transaction_time: datetime,
        expected_version: Optional[int] = None,
    ) -> ValueUnitDefinition:
        definition = self.require(code)
        definition.validate_for_transaction(
            transaction_time,
            expected_version=expected_version,
        )
        return definition

    def list_definitions(self) -> tuple[ValueUnitDefinition, ...]:
        return tuple(self._definitions[key] for key in sorted(self._definitions))


def default_value_unit_registry() -> ValueUnitRegistry:
    """Return the approved denomination metadata, expressed relative to Drika."""
    return ValueUnitRegistry(
        definitions=(
            ValueUnitDefinition("DRIKA", "Drika", "DRIKA", 1),
            ValueUnitDefinition("2FUNC", "2FUNC", "DRIKA", 5000),
            ValueUnitDefinition("SHIR", "SHIR", "DRIKA", 250),
            ValueUnitDefinition("SIGMA_SHIR", "Sigma SHIR", "DRIKA", 2500),
            ValueUnitDefinition("DRIK", "Drik", "DRIKA", 10_000_000_000),
        ),
        canonical_unit_code="DRIKA",
    )
