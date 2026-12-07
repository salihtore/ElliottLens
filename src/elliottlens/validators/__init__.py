"""Rule validators and common wave/leg/result domain types."""

from __future__ import annotations

from elliottlens.validators.diagonal import DiagonalVariant, diagonal_variant, is_diagonal
from elliottlens.validators.flat import FlatKind, classify_flat, is_flat
from elliottlens.validators.fractal import (
    FractalClass,
    check_leg_fractal,
    check_wave_fractal,
    classify_leg_fractal,
)
from elliottlens.validators.impulse import is_impulse
from elliottlens.validators.triangle import is_triangle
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
from elliottlens.validators.wxy import is_wxy
from elliottlens.validators.zigzag import is_zigzag

__all__ = [
    "CORRECTIVE_STRUCTURES",
    "MOTIVE_STRUCTURES",
    "DiagonalVariant",
    "Direction",
    "FlatKind",
    "FractalClass",
    "Leg",
    "Result",
    "StructureKind",
    "Wave",
    "WavePosition",
    "check_leg_fractal",
    "check_wave_fractal",
    "classify_flat",
    "classify_leg_fractal",
    "diagonal_variant",
    "is_diagonal",
    "is_flat",
    "is_impulse",
    "is_triangle",
    "is_wxy",
    "is_zigzag",
]
