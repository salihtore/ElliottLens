"""P14.1: recursive near-miss for a leg rejected by R-FRC-3 (R-FRC-4, R-PIV-6, R-DEC-2).

For one leg, every scale from the leg's own scale down to the finest verifying scale is
examined: how many sub-legs the leg spans there, whether the parser uses that scale, and the
best 3 sub-count candidates with ALL their violations (rule + sub-leg label).
"""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import pytest
from fractal_fixtures import fractal_prices, major_positions, pivots_from_prices

from elliottlens.data.loader import load_csv
from elliottlens.parser.near_miss import (
    MAX_LEG_DIAGNOSIS_CANDIDATES,
    LegScaleStatus,
    diagnose_leg,
)
from elliottlens.pivots import Pivot, extract_multiscale_pivots
from elliottlens.pivots.multiscale import fine_verification_scales
from elliottlens.rules import RuleId
from elliottlens.validators import StructureKind

ROOT = Path(__file__).resolve().parent.parent
KINDS = "53535"


def _levels(majors: tuple[float, ...], kinds: str = KINDS) -> dict[int, tuple[Pivot, ...]]:
    """Coarse scale 10 holds the majors, fine scale 2 every sub-leg."""
    fine = pivots_from_prices(fractal_prices(majors, kinds), scale=2)
    coarse = tuple(replace(fine[i], scale=10) for i in major_positions(kinds))
    return {10: coarse, 2: fine}


def _broken_wave_5_levels() -> dict[int, tuple[Pivot, ...]]:
    """Impulse whose wave 5 (130 -> 150) has sub-wave 2 below its start (129 < 130)."""
    levels = _levels((100.0, 120.0, 110.0, 140.0, 130.0, 150.0))
    fine = list(levels[2])
    w5 = major_positions(KINDS)[4]
    fine[w5 + 2] = replace(fine[w5 + 2], price=129.0)
    levels[2] = tuple(fine)
    return levels


def test_constant_is_three_candidates_per_scale() -> None:
    assert MAX_LEG_DIAGNOSIS_CANDIDATES == 3


def test_verifiable_leg_has_a_zero_violation_candidate_on_the_parser_scale() -> None:
    levels = _levels((100.0, 120.0, 110.0, 140.0, 130.0, 150.0))
    coarse = levels[10]
    diag = diagnose_leg(
        levels, start_bar=coarse[4].index, end_bar=coarse[5].index, scale=10, remaining_depth=1
    )
    assert diag.direction == "up"
    assert diag.endpoints_match_direction
    assert [level.scale for level in diag.levels] == [10, 2]
    own, fine = diag.levels
    assert own.status is LegScaleStatus.ATOMIC and not own.used_by_parser
    assert fine.used_by_parser and fine.sub_leg_count == 5
    assert fine.verified
    assert fine.candidates[0].violation_count == 0


def test_unverifiable_leg_lists_best_three_with_rule_and_sub_leg() -> None:
    levels = _broken_wave_5_levels()
    coarse = levels[10]
    diag = diagnose_leg(
        levels, start_bar=coarse[4].index, end_bar=coarse[5].index, scale=10, remaining_depth=1
    )
    fine = diag.levels[-1]
    assert fine.status is LegScaleStatus.SEARCHED
    assert not fine.verified
    assert 1 <= len(fine.candidates) <= MAX_LEG_DIAGNOSIS_CANDIDATES
    assert all(c.violation_count >= 1 for c in fine.candidates)
    impulse = next(c for c in fine.candidates if c.structure is StructureKind.IMPULSE)
    # Sub-wave 2 ends below sub-wave 1's start: R-IMP-1 on sub-leg "2".
    assert (RuleId.R_IMP_1, "2") in {(v.rule_id, v.leg) for v in impulse.violations}
    # Candidates are sorted: fewest violations first.
    counts = [c.violation_count for c in fine.candidates]
    assert counts == sorted(counts)


def test_leg_ending_on_wrong_pivot_kind_can_never_verify() -> None:
    """A down leg from a high to a high: its last atomic sub-leg points up (R-FRC-1/4)."""
    base = _levels((100.0, 120.0, 110.0, 140.0, 130.0, 150.0))
    coarse, fine = base[10], base[2]
    # After wave 5's high (150 H): a low (146 L) and a lower high (148 H). The leg
    # 150 H -> 148 H moves down but ends on a high.
    last = fine[-1]
    tail = (
        replace(last, index=last.index + 5, price=146.0, kind="L"),
        replace(last, index=last.index + 10, price=148.0, kind="H"),
    )
    levels = {
        10: (*coarse, *(replace(p, scale=10) for p in tail)),
        2: (*fine, *tail),
    }
    diag = diagnose_leg(
        levels, start_bar=last.index, end_bar=tail[-1].index, scale=10, remaining_depth=1
    )
    assert diag.direction == "down"
    assert (diag.start_kind, diag.end_kind) == ("H", "H")
    assert not diag.endpoints_match_direction
    assert not any(level.verified for level in diag.levels)


def test_outside_bar_endpoint_is_reported_with_r_piv_6() -> None:
    levels = _levels((100.0, 120.0, 110.0, 140.0, 130.0, 150.0))
    coarse = levels[10]
    fine = list(levels[2])
    pos = next(i for i, p in enumerate(fine) if p.index == coarse[5].index)
    fine.insert(pos + 1, replace(fine[pos], kind="L", price=fine[pos].price - 0.5))
    levels[2] = tuple(fine)
    diag = diagnose_leg(
        levels, start_bar=coarse[4].index, end_bar=coarse[5].index, scale=10, remaining_depth=1
    )
    fine_level = diag.levels[-1]
    assert fine_level.status is LegScaleStatus.OUTSIDE_BAR
    assert fine_level.rule_id is RuleId.R_PIV_6
    assert not fine_level.verified


def test_depth_budget_exhausted_is_reported() -> None:
    """With no depth left only 3/5 sub-leg spans can be classified (geometric)."""
    levels = _levels((100.0, 120.0, 110.0, 140.0, 130.0, 150.0), "53535")
    coarse = levels[10]
    diag = diagnose_leg(
        levels, start_bar=coarse[0].index, end_bar=coarse[3].index, scale=10, remaining_depth=0
    )
    own = diag.levels[0]
    assert own.sub_leg_count == 3
    # 3 legs on scale 10: geometric corrective is the only option, depth is not needed.
    assert own.status is LegScaleStatus.SEARCHED
    fine = diag.levels[-1]
    assert fine.status is LegScaleStatus.DEPTH_BUDGET
    assert fine.candidates == ()


def test_diagnosis_is_deterministic() -> None:
    levels = _broken_wave_5_levels()
    coarse = levels[10]
    args = {"start_bar": coarse[4].index, "end_bar": coarse[5].index, "scale": 10}
    assert diagnose_leg(levels, remaining_depth=1, **args) == diagnose_leg(
        levels, remaining_depth=1, **args
    )


def _real_xrp_path() -> Path | None:
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    path = Path(env) if env else ROOT / "data" / "xrpusdt_5m.csv"
    return path if path.exists() else None


@pytest.mark.skipif(_real_xrp_path() is None, reason="real XRP CSV not available (git-ignored)")
@pytest.mark.parametrize("start_bar", [682, 385])
def test_real_xrp_n15_fifth_leg_is_diagnosed(start_bar: int) -> None:
    """Gate P13: N=15, scale 30, 5th leg (682->876, 385->876) fails R-FRC-3."""
    path = _real_xrp_path()
    assert path is not None
    series = load_csv(path)
    hierarchy = extract_multiscale_pivots(series, (15, 30, 60), significance_filter=True)
    levels = {s: hierarchy.at_scale(s) for s in (15, 30, 60)}
    fine = fine_verification_scales(15)
    fine_h = extract_multiscale_pivots(series, (*fine, 15))
    levels.update({s: fine_h.at_scale(s) for s in fine})
    diag = diagnose_leg(levels, start_bar=start_bar, end_bar=876, scale=30, remaining_depth=1)
    assert diag.direction == "down"
    assert (diag.start_kind, diag.end_kind) == ("H", "H")
    assert not diag.endpoints_match_direction
    assert [level.scale for level in diag.levels] == [30, 15, 7, 3]
    assert not any(level.verified for level in diag.levels)
    # P15.3 (R-FRC-4 descent): the unverified leg is tried on every scale down to the set's
    # finest one (previously only on scale 30); an H->H leg is verified on none of them.
    assert diag.levels[0].used_by_parser  # not atomic on scale 30
    assert all(
        level.used_by_parser
        for level in diag.levels
        if level.status is not LegScaleStatus.ATOMIC
    )
    assert diag.verified_scale is None
