
"""Finance adapter for the official Native Ledger."""

from contextlib import contextmanager
from decimal import Decimal

from platform_core.native_ledger.contracts import NativeLedgerTransferRequest
from platform_core.native_ledger.value_unit_registry import (
    default_value_unit_registry,
)


class FinanceLedgerAdapter:
    """Expose typed Native Ledger operations to Finance."""

    def __init__(
        self,
        ledger_engine,
        drika_to_base_units,
        value_unit_registry=None,
        decimal_drika_to_base_units=None,
    ):
        if not callable(drika_to_base_units):
            raise TypeError("drika_to_base_units must be callable")
        if (
            decimal_drika_to_base_units is not None
            and not callable(decimal_drika_to_base_units)
        ):
            raise TypeError("decimal_drika_to_base_units must be callable")

        self._ledger_engine = ledger_engine
        self._drika_to_base_units = drika_to_base_units
        self._decimal_drika_to_base_units = decimal_drika_to_base_units
        self._value_unit_registry = (
            value_unit_registry
            if value_unit_registry is not None
            else default_value_unit_registry()
        )

    def get_value_unit(self, code):
        """Read one denomination definition through the official adapter."""
        return self._value_unit_registry.get(code)

    def list_value_units(self):
        """List denomination definitions without exposing registry storage."""
        return self._value_unit_registry.list_definitions()

    def convert_value_unit_to_base_units(
        self,
        amount,
        unit_code,
        transaction_time,
        expected_version=None,
    ):
        """Validate and exactly convert a registered value unit to Native Ledger units."""
        if isinstance(amount, bool) or not isinstance(amount, (int, Decimal)):
            raise TypeError("amount must be an integer or Decimal")

        if isinstance(amount, Decimal):
            if not amount.is_finite():
                raise ValueError("amount must be finite")
        if amount <= 0:
            raise ValueError("amount must be positive")

        definition = self._value_unit_registry.require_for_transaction(
            unit_code,
            transaction_time,
            expected_version=expected_version,
        )

        if isinstance(amount, int):
            numerator = amount * definition.ratio_numerator
            drika_amount, remainder = divmod(
                numerator,
                definition.ratio_denominator,
            )

            if remainder:
                raise ValueError(
                    "conversion cannot be represented exactly in whole Drika"
                )

            if drika_amount <= 0:
                raise ValueError("converted Drika amount must be positive")

            base_units = self._drika_to_base_units(drika_amount)
        else:
            if self._decimal_drika_to_base_units is None:
                raise ValueError("Decimal Drika conversion is not configured")

            sign, digits, exponent = amount.as_tuple()
            coefficient = 0
            for digit in digits:
                coefficient = coefficient * 10 + digit

            decimal_places = max(0, -exponent)
            if decimal_places > 18:
                raise ValueError("amount supports at most 18 decimal places")

            numerator = (
                coefficient
                * (10 ** max(0, exponent))
                * definition.ratio_numerator
            )
            denominator = (
                (10 ** max(0, -exponent))
                * definition.ratio_denominator
            )

            twos = 0
            fives = 0
            while denominator % 2 == 0:
                denominator //= 2
                twos += 1
            while denominator % 5 == 0:
                denominator //= 5
                fives += 1

            if denominator != 1:
                raise ValueError("conversion cannot be represented exactly")

            scale = max(twos, fives)
            if scale > 18:
                raise ValueError("conversion exceeds 18 decimal places")

            scaled_numerator = numerator * (10 ** scale)
            drika_coefficient, remainder = divmod(
                scaled_numerator,
                (2 ** twos) * (5 ** fives),
            )
            if remainder:
                raise ValueError("conversion cannot be represented exactly")

            drika_amount = Decimal(
                (
                    0,
                    tuple(int(digit) for digit in str(drika_coefficient)),
                    -scale,
                )
            )
            if sign:
                drika_amount = -drika_amount

            base_units = self._decimal_drika_to_base_units(drika_amount)

        if (
            isinstance(base_units, bool)
            or not isinstance(base_units, int)
            or base_units <= 0
        ):
            raise ValueError("Drika conversion returned invalid base units")

        return base_units

    def prepare_storage(self):
        """Request storage preparation without exposing connections."""
        self._ledger_engine.prepare_storage()

    @contextmanager
    def transaction(self, immediate=True):
        """Provide the typed Native Ledger transaction contract."""
        with self._ledger_engine.transaction(immediate=immediate) as transaction:
            yield transaction

    def load_ledger_state(self):
        """Read persistent state through the official ledger transaction."""
        with self._ledger_engine.transaction() as transaction:
            return transaction.load_ledger_state()

    def transfer(self, request):
        """Execute a transfer through the Native Ledger."""
        native_request = NativeLedgerTransferRequest(
            operation_id=request.tx_id,
            sender=request.sender,
            recipient=request.recipient,
            amount_base_units=request.amount,
            requested_value=getattr(request, "requested_value", None),
            requested_unit_code=getattr(request, "requested_unit_code", None),
        )
        with self._ledger_engine.transaction() as transaction:
            return transaction.transfer(native_request)

    def transfer_with_fee(self, request):
        """Validate conversion and execute one atomic transfer."""
        expected = self._drika_to_base_units(request.fee_drika)
        if expected != request.fee_base_units:
            raise ValueError(
                "fee base units do not match exact Drika conversion"
            )
        with self._ledger_engine.transaction() as transaction:
            return transaction.transfer_with_fee(request)

    def close(self):
        """Release resources owned by the OS engine."""
        self._ledger_engine.close()
