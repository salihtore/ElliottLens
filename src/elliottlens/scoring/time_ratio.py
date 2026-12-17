"""Wave duration / time-ratio guideline scoring (G-TIME-1; never a violation)."""

from __future__ import annotations

from elliottlens.parser.recursive import WaveNode
from elliottlens.rules import GuidelineId
from elliottlens.scoring.config import FibonacciTargetSpec
from elliottlens.scoring.fibonacci import ratio_proximity
from elliottlens.validators.types import DOUBLE_STRUCTURES, MOTIVE_STRUCTURES, StructureKind

APPLIED_GUIDELINES: tuple[GuidelineId, ...] = (GuidelineId.G_TIME_1,)
NEUTRAL_TIME_SCORE: float = 0.5
FIVE_WAVE_COUNT: int = 5
THREE_WAVE_COUNT: int = 3
THREE_WAVE_STRUCTURES: frozenset[StructureKind] = DOUBLE_STRUCTURES | {
    StructureKind.ZIGZAG,
    StructureKind.FLAT,
}

MOTIVE_TIME_SPEC: FibonacciTargetSpec = FibonacciTargetSpec(
    targets=(0.618, 1.0, 1.618, 2.618),
    sigma=0.50,
)
CORRECTIVE_PAIR_TIME_SPEC: FibonacciTargetSpec = FibonacciTargetSpec(
    targets=(1.0, 1.618, 2.618),
    sigma=0.60,
)
ABC_C_VS_A_TIME_SPEC: FibonacciTargetSpec = FibonacciTargetSpec(
    targets=(0.618, 1.0, 1.618),
    sigma=0.50,
)
ABC_B_VS_A_TIME_SPEC: FibonacciTargetSpec = FibonacciTargetSpec(
    targets=(0.382, 0.618, 1.0),
    sigma=0.45,
)


def score_time_ratio(node: WaveNode) -> float:
    """Score wave bar-duration proportionality in ``[0.0, 1.0]`` (guideline G-TIME-1).

    Time ratios are strictly guidelines used for ranking and never invalidate a count.

    Args:
        node: Parsed ``WaveNode`` whose children carry ``start_pivot_index`` and
            ``end_pivot_index``.

    Returns:
        Deterministic time-ratio score in ``[0.0, 1.0]``.
    """
    children = node.children
    if not children:
        return NEUTRAL_TIME_SCORE

    durations = [child.end_pivot_index - child.start_pivot_index for child in children]
    if any(d <= 0 for d in durations):
        return NEUTRAL_TIME_SCORE

    if node.structure in MOTIVE_STRUCTURES and len(durations) == FIVE_WAVE_COUNT:
        d1, d2, d3, d4, d5 = durations
        s_31 = ratio_proximity(d3 / d1, MOTIVE_TIME_SPEC)
        s_51 = ratio_proximity(d5 / d1, MOTIVE_TIME_SPEC)
        s_42 = ratio_proximity(d4 / d2, CORRECTIVE_PAIR_TIME_SPEC)
        return (s_31 + s_51 + s_42) / 3.0

    if (
        node.structure in THREE_WAVE_STRUCTURES
        and len(durations) == THREE_WAVE_COUNT
    ):
        da, db, dc = durations
        s_ca = ratio_proximity(dc / da, ABC_C_VS_A_TIME_SPEC)
        s_ba = ratio_proximity(db / da, ABC_B_VS_A_TIME_SPEC)
        return (s_ca + s_ba) / 2.0

    if len(durations) == FIVE_WAVE_COUNT:
        ratios = [durations[i + 1] / durations[i] for i in range(4)]
        return sum(ratio_proximity(r, ABC_C_VS_A_TIME_SPEC) for r in ratios) / len(ratios)

    return NEUTRAL_TIME_SCORE


__all__ = [
    "APPLIED_GUIDELINES","NEUTRAL_TIME_SCORE", "score_time_ratio"]
