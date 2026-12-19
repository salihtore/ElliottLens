"""The label audit functions in the strict condition (before P35.1: the engine verifies the legs).

P35 condition pinning: tests written for the engine's verification (R-FRC-3/4/5) import the
audit functions from here; their expected values are unchanged. The default condition (the user
is trusted) has its own tests in ``test_label_trust.py``.
"""

from __future__ import annotations

from functools import partial

from elliottlens.labels import audit

audit_count = partial(audit.audit_count, strict=True)
audit_gold_set = partial(audit.audit_gold_set, strict=True)
audit_gold_set_at_scales = partial(audit.audit_gold_set_at_scales, strict=True)
audit_label_counts = partial(audit.audit_label_counts, strict=True)
