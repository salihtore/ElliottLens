"""Deterministic pivot builders with verified internal structure for parser tests (R-FRC-4).

Since P11.6 an atomic leg (no interior pivots) is base degree and unverified, so test
patterns must carry their sub-legs: motive legs subdivide into 5, corrective legs into 3.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise

from elliottlens.pivots import Pivot

# Sub-leg boundaries as fractions of the parent leg (all satisfy R-IMP-1..3 / R-FRC-1).
# Motive: wave 4 stays out of wave 1, so a base-degree 5 is an impulse, no diagonal (R-DIA-7).
MOTIVE_FRACTIONS: tuple[float, ...] = (0.30, 0.15, 0.75, 0.60, 1.0)
CORRECTIVE_FRACTIONS: tuple[float, ...] = (0.65, 0.35, 1.0)
PRICE_DECIMALS: int = 4


def subdivide(start: float, end: float, kind: str) -> list[float]:
    """Return the interior + end prices of a leg: ``"5"`` (motive) or ``"3"`` (corrective)."""
    fractions = MOTIVE_FRACTIONS if kind == "5" else CORRECTIVE_FRACTIONS
    return [round(start + (end - start) * f, PRICE_DECIMALS) for f in fractions]


ZIGZAG_A_FRACTION: float = 0.7
ZIGZAG_B_FRACTION: float = 0.4
LEG_COUNT_BY_KIND: dict[str, int] = {"1": 1, "3": 3, "5": 5, "z": 13}


def zigzag_interior(start: float, end: float) -> list[float]:
    """5-3-5 zigzag interior + end price (A to 70%, B back to 40%, C to ``end``)."""
    a_end = start + (end - start) * ZIGZAG_A_FRACTION
    b_end = start + (end - start) * ZIGZAG_B_FRACTION
    return subdivide(start, a_end, "5") + subdivide(a_end, b_end, "3") + subdivide(b_end, end, "5")


def fractal_prices(majors: Sequence[float], kinds: str) -> tuple[float, ...]:
    """Subdivide consecutive ``majors`` legs by ``kinds``.

    Kinds: ``"1"`` atomic, ``"3"`` corrective, ``"5"`` motive, ``"z"`` 5-3-5 zigzag
    (e.g. ``"53535"``, ``"335"``, ``"5z5z5"``).
    """
    if len(kinds) != len(majors) - 1:
        raise ValueError("kinds needs one entry per major leg")
    prices: list[float] = [float(majors[0])]
    for (a, b), kind in zip(pairwise(majors), kinds, strict=True):
        if kind == "1":
            prices.append(float(b))
        elif kind == "z":
            prices.extend(zigzag_interior(float(a), float(b)))
        else:
            prices.extend(subdivide(float(a), float(b), kind))
    return tuple(prices)


def pivots_from_prices(
    prices: Sequence[float],
    *,
    step: int = 5,
    scale: int = 5,
) -> tuple[Pivot, ...]:
    """Alternating pivots at bar ``i * step`` (kind inferred from the first move)."""
    up = prices[1] > prices[0]
    t0 = datetime(2025, 1, 1, tzinfo=UTC)
    return tuple(
        Pivot(
            index=i * step,
            timestamp=t0 + timedelta(minutes=5 * i * step),
            price=float(p),
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=scale,
        )
        for i, p in enumerate(prices)
    )


def major_positions(kinds: str) -> tuple[int, ...]:
    """Positions of the major boundary pivots inside ``fractal_prices(majors, kinds)``."""
    positions = [0]
    for kind in kinds:
        positions.append(positions[-1] + LEG_COUNT_BY_KIND[kind])
    return tuple(positions)
