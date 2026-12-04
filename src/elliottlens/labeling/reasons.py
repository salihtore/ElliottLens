"""Stable reason tags used when rejecting an Elliott Wave count."""

REJECTION_REASON_TAGS: tuple[tuple[str, str], ...] = (
    ("fractal_violation", "Fraktal ihlali"),
    ("wrong_pivot", "Yanlış pivot"),
    ("structure_mismatch", "Yapı uyuşmazlığı"),
    ("incomplete_data", "Eksik veri"),
    ("other", "Diğer"),
)
REJECTION_REASON_CODES = frozenset(code for code, _ in REJECTION_REASON_TAGS)

__all__ = ["REJECTION_REASON_CODES", "REJECTION_REASON_TAGS"]
