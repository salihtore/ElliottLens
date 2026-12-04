"""Rule validators and common wave/leg/result domain types."""

from __future__ import annotations

from elliottlens.validators.diagonal import DiagonalKind, is_diagonal
from elliottlens.validators.impulse import is_impulse
from elliottlens.validators.types import (
    CORRECTIVE_STRUCTURES,
    MOTIVE_STRUCTURES,
    Direction,
    Leg,
    Result,
    StructureKind,
    Wave,
    WavePosition,
)
from elliottlens.validators.zigzag import is_zigzag

__all__ = [
    "CORRECTIVE_STRUCTURES",
    "MOTIVE_STRUCTURES",
    "DiagonalKind",
    "Direction",
    "Leg",
    "Result",
    "StructureKind",
    "Wave",
    "WavePosition",
    "is_diagonal",
    "is_impulse",
    "is_zigzag",
]
