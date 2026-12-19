"""YAML configuration loader for ElliottLens scoring weights and guidelines."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DEFAULT_SCORING_CONFIG_PATH: Path = (
    Path(__file__).resolve().parents[3] / "config" / "scoring.yaml"
)
# R-ZZ-3: score multiplier per truncated-c zigzag when the YAML omits ``penalties``.
DEFAULT_TRUNCATED_C_FACTOR: float = 0.8
# G-FLT-2: score multiplier per flat with B/A > 1.382 when the YAML omits it.
DEFAULT_FLAT_B_OVER_MAX_FACTOR: float = 0.8
# G-FLT-3: score multiplier per flat with a triple structure as A or B when the YAML omits it.
DEFAULT_FLAT_TRIPLE_LEG_FACTOR: float = 0.95
# G-FLT-4: score multiplier per flat with 0.786 <= B/A < 0.80 when the YAML omits it.
DEFAULT_FLAT_SHALLOW_B_FACTOR: float = 0.9
# G-DIA-2: raw weight of the diagonal shape component.
DEFAULT_DIAGONAL_SHAPE_WEIGHT: float = 0.20
# P31.3: weight names of earlier configs; refused so that a guideline is not silently off.
REMOVED_WEIGHTS: tuple[str, ...] = ("diagonal_overlap",)


@dataclass(frozen=True, slots=True)
class ScoringWeights:
    """Normalized guideline weights for composite count scoring."""

    fibonacci: float = 0.50
    alternation: float = 0.30
    time_ratio: float = 0.20
    diagonal_shape: float = DEFAULT_DIAGONAL_SHAPE_WEIGHT  # G-DIA-2

    def __post_init__(self) -> None:
        for name, val in (
            ("fibonacci", self.fibonacci),
            ("alternation", self.alternation),
            ("time_ratio", self.time_ratio),
            ("diagonal_shape", self.diagonal_shape),
        ):
            if not math.isfinite(val) or val < 0.0:
                raise ValueError(f"Weight {name!r} must be finite and >= 0, got {val!r}")

        total = self.fibonacci + self.alternation + self.time_ratio + self.diagonal_shape
        if total <= 0.0:
            raise ValueError("Scoring weights sum must be > 0")

        if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=1e-12):
            object.__setattr__(self, "fibonacci", self.fibonacci / total)
            object.__setattr__(self, "alternation", self.alternation / total)
            object.__setattr__(self, "time_ratio", self.time_ratio / total)
            object.__setattr__(self, "diagonal_shape", self.diagonal_shape / total)


@dataclass(frozen=True, slots=True)
class FibonacciTargetSpec:
    """Target ratios and Gaussian decay width ``sigma`` for a single Fibonacci guideline."""

    targets: tuple[float, ...]
    sigma: float

    def __post_init__(self) -> None:
        if not self.targets:
            raise ValueError("FibonacciTargetSpec.targets must be non-empty")
        if self.sigma <= 0.0:
            raise ValueError(f"FibonacciTargetSpec.sigma must be > 0, got {self.sigma}")


@dataclass(frozen=True, slots=True)
class FibonacciConfig:
    """Loaded ratio targets from YAML (G-FIB-1, G-FIB-2, G-FLT-1, G-FLT-2)."""

    wave2_retracement: FibonacciTargetSpec
    wave4_retracement: FibonacciTargetSpec
    wave3_vs_wave1: FibonacciTargetSpec
    wave5_vs_wave1: FibonacciTargetSpec
    wave5_vs_wave1_to_3: FibonacciTargetSpec
    wave_c_vs_a: FibonacciTargetSpec  # zigzag only
    zigzag_b_vs_a: FibonacciTargetSpec
    flat_expanded_b_vs_a: FibonacciTargetSpec  # G-FLT-2
    flat_c_vs_a: FibonacciTargetSpec  # G-FLT-1: regular and running
    flat_expanded_c_vs_a: FibonacciTargetSpec  # G-FLT-1


@dataclass(frozen=True, slots=True)
class ScoringConfig:
    """Complete scoring configuration loaded from ``config/scoring.yaml``."""

    weights: ScoringWeights
    fibonacci: FibonacciConfig
    truncated_c_factor: float = DEFAULT_TRUNCATED_C_FACTOR
    flat_b_over_max_factor: float = DEFAULT_FLAT_B_OVER_MAX_FACTOR
    flat_triple_leg_factor: float = DEFAULT_FLAT_TRIPLE_LEG_FACTOR
    flat_shallow_b_factor: float = DEFAULT_FLAT_SHALLOW_B_FACTOR

    def __post_init__(self) -> None:
        for rule, name, factor in (
            ("R-ZZ-3", "truncated_c_factor", self.truncated_c_factor),
            ("G-FLT-2", "flat_b_over_max_factor", self.flat_b_over_max_factor),
            ("G-FLT-3", "flat_triple_leg_factor", self.flat_triple_leg_factor),
            ("G-FLT-4", "flat_shallow_b_factor", self.flat_shallow_b_factor),
        ):
            if not math.isfinite(factor) or not 0.0 < factor <= 1.0:
                raise ValueError(f"{rule}: {name} must be in (0, 1], got {factor!r}")


def _parse_target_spec(raw: Mapping[str, Any], name: str) -> FibonacciTargetSpec:
    if "targets" not in raw or "sigma" not in raw:
        raise ValueError(f"Fibonacci config section {name!r} requires 'targets' and 'sigma'")
    targets = tuple(float(v) for v in raw["targets"])
    sigma = float(raw["sigma"])
    return FibonacciTargetSpec(targets=targets, sigma=sigma)


def _read_yaml(path: str | Path | None) -> dict[str, Any]:
    file_path = Path(path) if path is not None else DEFAULT_SCORING_CONFIG_PATH
    if not file_path.is_file():
        raise FileNotFoundError(f"Scoring config file not found: {file_path}")
    loaded = yaml.safe_load(file_path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise TypeError(f"Scoring config must be a YAML mapping: {file_path}")
    return loaded


def _parse_fibonacci_section(data: Mapping[str, Any]) -> FibonacciConfig:
    fib = data.get("fibonacci")
    if not isinstance(fib, Mapping):
        raise TypeError("Scoring config missing 'fibonacci' mapping section")

    return FibonacciConfig(
        wave2_retracement=_parse_target_spec(fib["wave2_retracement"], "wave2_retracement"),
        wave4_retracement=_parse_target_spec(fib["wave4_retracement"], "wave4_retracement"),
        wave3_vs_wave1=_parse_target_spec(fib["wave3_vs_wave1"], "wave3_vs_wave1"),
        wave5_vs_wave1=_parse_target_spec(fib["wave5_vs_wave1"], "wave5_vs_wave1"),
        wave5_vs_wave1_to_3=_parse_target_spec(
            fib["wave5_vs_wave1_to_3"], "wave5_vs_wave1_to_3"
        ),
        wave_c_vs_a=_parse_target_spec(fib["wave_c_vs_a"], "wave_c_vs_a"),
        zigzag_b_vs_a=_parse_target_spec(fib["zigzag_b_vs_a"], "zigzag_b_vs_a"),
        flat_expanded_b_vs_a=_parse_target_spec(
            fib["flat_expanded_b_vs_a"], "flat_expanded_b_vs_a"
        ),
        flat_c_vs_a=_parse_target_spec(fib["flat_c_vs_a"], "flat_c_vs_a"),
        flat_expanded_c_vs_a=_parse_target_spec(
            fib["flat_expanded_c_vs_a"], "flat_expanded_c_vs_a"
        ),
    )


def _parse_weights_section(data: Mapping[str, Any]) -> ScoringWeights:
    raw = data.get("weights")
    if raw is None:
        return ScoringWeights()
    if not isinstance(raw, Mapping):
        raise TypeError("Scoring config 'weights' section must be a mapping")
    required = ("fibonacci", "alternation", "time_ratio")
    missing = [key for key in required if key not in raw]
    if missing:
        raise ValueError(f"Scoring config 'weights' missing key(s): {', '.join(missing)}")
    removed = [key for key in REMOVED_WEIGHTS if key in raw]
    if removed:
        raise ValueError(
            f"Scoring config 'weights' has removed key(s): {', '.join(removed)} "
            "(G-DIA-2: use diagonal_shape)"
        )
    return ScoringWeights(
        fibonacci=float(raw["fibonacci"]),
        alternation=float(raw["alternation"]),
        time_ratio=float(raw["time_ratio"]),
        # P16.2: a weights section written without the key keeps its old three-way split.
        diagonal_shape=float(raw.get("diagonal_shape", 0.0)),
    )


def _parse_penalties_section(data: Mapping[str, Any]) -> dict[str, float]:
    """Penalty factors by ``ScoringConfig`` field name; omitted ones take their default."""
    raw = data.get("penalties")
    if raw is None:
        raw = {}
    if not isinstance(raw, Mapping):
        raise TypeError("Scoring config 'penalties' section must be a mapping")
    defaults = {
        "truncated_c_factor": DEFAULT_TRUNCATED_C_FACTOR,
        "flat_b_over_max_factor": DEFAULT_FLAT_B_OVER_MAX_FACTOR,
        "flat_triple_leg_factor": DEFAULT_FLAT_TRIPLE_LEG_FACTOR,
        "flat_shallow_b_factor": DEFAULT_FLAT_SHALLOW_B_FACTOR,
    }
    return {name: float(raw.get(name, default)) for name, default in defaults.items()}


def load_fibonacci_config(path: str | Path | None = None) -> FibonacciConfig:
    """Load Fibonacci guideline targets and sigmas from ``config/scoring.yaml``."""
    return _parse_fibonacci_section(_read_yaml(path))


def load_scoring_config(path: str | Path | None = None) -> ScoringConfig:
    """Load complete weights and Fibonacci configuration from ``config/scoring.yaml``."""
    data = _read_yaml(path)
    return ScoringConfig(
        weights=_parse_weights_section(data),
        fibonacci=_parse_fibonacci_section(data),
        **_parse_penalties_section(data),
    )


__all__ = [
    "DEFAULT_DIAGONAL_SHAPE_WEIGHT",
    "DEFAULT_FLAT_B_OVER_MAX_FACTOR",
    "DEFAULT_FLAT_SHALLOW_B_FACTOR",
    "DEFAULT_FLAT_TRIPLE_LEG_FACTOR",
    "DEFAULT_SCORING_CONFIG_PATH",
    "DEFAULT_TRUNCATED_C_FACTOR",
    "FibonacciConfig",
    "FibonacciTargetSpec",
    "ScoringConfig",
    "ScoringWeights",
    "load_fibonacci_config",
    "load_scoring_config",
]
