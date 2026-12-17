"""Rule validators and common wave/leg/result domain types."""

from __future__ import annotations

from elliottlens.validators.complex import (
    complex_structure,
    is_complex,
    is_double_combo,
    is_double_zigzag,
    is_triple_combo,
    is_triple_zigzag,
)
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
    "complex_structure",
    "diagonal_variant",
    "is_complex",
    "is_diagonal",
    "is_double_combo",
    "is_double_zigzag",
    "is_flat",
    "is_impulse",
    "is_triangle",
    "is_triple_combo",
    "is_triple_zigzag",
    "is_zigzag",
]
