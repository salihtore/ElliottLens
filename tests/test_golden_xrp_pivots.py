"""Golden tests against tests/golden/xrp_c_5m_pixel_pivots_N25.json (P2.5)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from elliottlens.data import OHLCVSeries, generate_synthetic_ohlcv
from elliottlens.pivots import Pivot, extract_multiscale_pivots, extract_pivots

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_PATH = ROOT / "tests" / "golden" / "xrp_c_5m_pixel_pivots_N25.json"
PIXELS_PER_BAR: int = 3
PIXEL_PRICE_CEILING: float = 1000.0
BOUNDARY_PAD_MARGIN: float = 100.0


def _load_golden() -> tuple[int, tuple[tuple[int, str, float], ...]]:
    payload = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    n = int(payload["N"])
    raw_pivots = payload["pivots"]
    x0 = int(raw_pivots[0]["x"])
    entries: list[tuple[int, str, float]] = []
    for item in raw_pivots:
        bar_offset = round((int(item["x"]) - x0) / PIXELS_PER_BAR)
        # Pixel y increases downward; invert so larger values represent higher prices.
        price = PIXEL_PRICE_CEILING - float(item["y"])
        entries.append((bar_offset, str(item["type"]), price))
    return n, tuple(entries)


def _build_reconstructed_series(
    n: int,
    entries: Sequence[tuple[int, str, float]],
) -> tuple[OHLCVSeries, tuple[tuple[int, str, float], ...]]:
    """Build a padded synthetic OHLCV series matching the pixel golden coordinates."""
    _, first_kind, first_price = entries[0]
    last_offset, last_kind, last_price = entries[-1]

    # Pad N bars on each side so the first and last golden pivots are valid interior N-bar extrema.
    lead_price = (
        first_price - BOUNDARY_PAD_MARGIN
        if first_kind == "H"
        else first_price + BOUNDARY_PAD_MARGIN
    )
    tail_price = (
        last_price + BOUNDARY_PAD_MARGIN
        if last_kind == "L"
        else last_price - BOUNDARY_PAD_MARGIN
    )

    shifted = tuple((offset + n, kind, price) for offset, kind, price in entries)
    waypoints: list[tuple[int, float]] = [(0, lead_price)]
    waypoints.extend((bar_idx, price) for bar_idx, _, price in shifted)
    waypoints.append((last_offset + 2 * n, tail_price))

    dataset = generate_synthetic_ohlcv(waypoints, symbol="XRPUSDT", timeframe="5m")
    return dataset.series, shifted


def _relative_sign(a: float, b: float) -> int:
    if a < b:
        return -1
    if a > b:
        return 1
    return 0


def _matches_golden_structure(
    pivots: Sequence[Pivot],
    expected_kinds: Sequence[str],
    expected_prices: Sequence[float],
) -> bool:
    """Return True if pivots contain a contiguous window matching types and relative ordering."""
    target_len = len(expected_kinds)
    if len(pivots) < target_len:
        return False

    for start in range(len(pivots) - target_len + 1):
        window = pivots[start : start + target_len]
        if [p.kind for p in window] != list(expected_kinds):
            continue
        order_ok = True
        for i in range(target_len):
            for j in range(i + 1, target_len):
                if _relative_sign(window[i].price, window[j].price) != _relative_sign(
                    expected_prices[i], expected_prices[j]
                ):
                    order_ok = False
                    break
            if not order_ok:
                break
        if order_ok:
            return True
    return False


def test_golden_xrp_reconstructed_series_reproduces_exact_n25_structure() -> None:
    """N=25 pivot extraction reproduces all 14 golden XRP pivots, types, and relative ordering."""
    n, entries = _load_golden()
    series, shifted = _build_reconstructed_series(n, entries)

    pivots = extract_pivots(series, n=n)

    expected_indices = [idx for idx, _, _ in shifted]
    expected_kinds = [kind for _, kind, _ in shifted]
    expected_prices = [price for _, _, price in shifted]

    assert len(pivots) == len(shifted)
    assert [p.index for p in pivots] == expected_indices
    assert [p.kind for p in pivots] == expected_kinds
    assert [p.price for p in pivots] == expected_prices
    assert _matches_golden_structure(pivots, expected_kinds, expected_prices)


def test_golden_xrp_multiscale_preserves_n25_level_and_hierarchy() -> None:
    """Multi-scale extraction at [5, 10, 25] reproduces the exact N=25 golden pivots."""
    n, entries = _load_golden()
    series, shifted = _build_reconstructed_series(n, entries)

    hierarchy = extract_multiscale_pivots(series, scales=[5, 10, n])

    n25 = hierarchy.at_scale(n)
    assert [(p.index, p.kind, p.price) for p in n25] == list(shifted)
    assert {(p.index, p.kind) for p in n25} <= {(p.index, p.kind) for p in hierarchy.at_scale(10)}
    assert {(p.index, p.kind) for p in hierarchy.at_scale(10)} <= {
        (p.index, p.kind) for p in hierarchy.at_scale(5)
    }


def test_golden_structure_matcher_rejects_broken_order() -> None:
    """Structural matcher returns False when relative price ordering is violated."""
    n, entries = _load_golden()
    series, shifted = _build_reconstructed_series(n, entries)
    pivots = extract_pivots(series, n=n)

    expected_kinds = [kind for _, kind, _ in shifted]
    broken_prices = [price for _, _, price in shifted]
    broken_prices[0], broken_prices[2] = broken_prices[2], broken_prices[0]

    assert not _matches_golden_structure(pivots, expected_kinds, broken_prices)


# P18.6: the skipped ``test_golden_xrp_real_ohlcv_when_provided_in_data_dir`` needed
# data/xrp_c_5m.csv, whose source (the screenshot window) is unknown and cannot be produced
# from local data (P17.6). Its invariant -- a hand-identified structure is reproduced by the
# detector's N-pivots: same kinds, same relative price order, exact wicks (R-PIV-1, R-MEAS-1)
# -- is checked on the gold label set instead. A gold count's pivots need not be consecutive
# pivots of its scale (legs hold interior pivots, R-PIV-2 tie pairs), so the hand pivots are
# looked up by bar and kind and the structure matcher runs on that selection.
LABELS_DIR = ROOT / "data" / "labels"


def test_gold_counts_are_reproduced_by_their_count_scale_pivots() -> None:
    """Every gold count on a count scale: its pivots are that scale's pivots, in order."""
    from elliottlens.labels.audit import audit_count
    from elliottlens.labels.goldset import discover_label_set

    if not LABELS_DIR.is_dir() or not any(LABELS_DIR.glob("*.json")):
        pytest.skip("data/labels/ not present (data/ is git-ignored).")
    from elliottlens.api.service import analysis_levels

    checked = 0
    for key, label_file, count in discover_label_set(LABELS_DIR).gold_counts():
        audit = audit_count(label_file.series, count, key=key)
        if audit.count_scale is None:
            continue  # some hand pivot is no detector pivot there: reported by P17.3, not here
        levels = analysis_levels(label_file.series, audit.base_scale).pivots_by_scale
        by_key = {(p.index, p.kind): p for p in levels[audit.count_scale]}
        selected = [by_key[(p.bar, p.kind)] for p in count.pivots]
        kinds = [p.kind for p in count.pivots]
        prices = [p.price for p in count.pivots]
        assert [p.price for p in selected] == prices, key  # exact wicks, R-MEAS-1
        assert [p.index for p in selected] == sorted({p.index for p in selected}), key
        assert _matches_golden_structure(selected, kinds, prices), key
        checked += 1
    assert checked > 0
