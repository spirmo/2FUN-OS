"""Finance adapter for the official Native Ledger."""

from contextlib import contextmanager

from platform_core.native_ledger.contracts import NativeLedgerTransferRequest


class FinanceLedgerAdapter:
    """Expose typed Native Ledger operations to Finance."""

    def __init__(self, ledger_engine, drika_to_base_units):
        if not callable(drika_to_base_units):
            raise TypeError("drika_to_base_units must be callable")
        self._ledger_engine = ledger_engine
        self._drika_to_base_units = drika_to_base_units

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
