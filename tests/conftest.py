"""Shared session fixtures (P16.4): the real XRP 5m series is loaded once per session."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from elliottlens.data.loader import load_csv
from elliottlens.data.schema import OHLCVSeries

REAL_XRP_CSV = Path(__file__).resolve().parent.parent / "data" / "xrpusdt_5m.csv"


def real_xrp_csv() -> Path | None:
    """``ELLIOTTLENS_XRP_CSV`` if set and present, else ``data/xrpusdt_5m.csv`` if present."""
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    for candidate in (Path(env) if env else None, REAL_XRP_CSV):
        if candidate is not None and candidate.is_file():
            return candidate
    return None


@pytest.fixture(scope="session")
def real_xrp_series() -> OHLCVSeries:
    """The git-ignored real XRP 5m series, loaded once per session; skip when absent."""
    path = real_xrp_csv()
    if path is None:
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    return load_csv(path)
