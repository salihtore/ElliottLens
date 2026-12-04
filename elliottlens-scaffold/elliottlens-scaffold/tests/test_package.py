"""Tests for the elliottlens package skeleton (P0.1)."""

from __future__ import annotations

import elliottlens


def test_package_exposes_version() -> None:
    """Package imports cleanly and exposes a non-empty __version__ string."""
    assert isinstance(elliottlens.__version__, str)
    assert len(elliottlens.__version__) > 0
