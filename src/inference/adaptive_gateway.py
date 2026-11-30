"""Opt-in integration seam; default behavior is exactly the existing baseline API."""
from .adaptive_expense import AdaptiveExpenseClassifier, SafeCorrectionStore, StoreUnavailable
from .bank_expense import BankExpenseClassifier


class ExperimentalExpenseGateway:
    def __init__(self, *, enabled=False, store=None):
        self.baseline = BankExpenseClassifier()
        self.mode = 'baseline'
        self.adaptive = None
        if enabled:
            try:
                self.adaptive = AdaptiveExpenseClassifier(store=store, baseline=self.baseline)
                self.mode = 'adaptive_experimental'
            except StoreUnavailable:
                self.mode = 'baseline_fallback_store_unavailable'

    def predict(self, description):
        return self.adaptive.predict(description) if self.adaptive else self.baseline.predict(description)

    def confirm_correction(self, description, category, *, family_id=None, alias=None, alias_confirmed=False):
        if self.adaptive is None:
            raise RuntimeError('adaptive mode is not available')
        return self.adaptive.store.add(description, category, confirmed=True, family_id=family_id,
                                       alias=alias, alias_confirmed=alias_confirmed)

    def undo_correction(self, record_id):
        if self.adaptive is None:
            raise RuntimeError('adaptive mode is not available')
        return self.adaptive.store.delete(record_id)
