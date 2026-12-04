"""YAML configuration loader for ElliottLens scoring guidelines."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DEFAULT_SCORING_CONFIG_PATH: Path = (
    Path(__file__).resolve().parents[3] / "config" / "scoring.yaml"
)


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
    """Loaded Fibonacci scoring parameters from YAML (G-FIB-1, G-FIB-2)."""

    wave2_retracement: FibonacciTargetSpec
    wave4_retracement: FibonacciTargetSpec
    wave3_vs_wave1: FibonacciTargetSpec
    wave5_vs_wave1: FibonacciTargetSpec
    wave5_vs_wave1_to_3: FibonacciTargetSpec
    wave_c_vs_a: FibonacciTargetSpec
    wave_b_vs_a: FibonacciTargetSpec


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


def load_fibonacci_config(path: str | Path | None = None) -> FibonacciConfig:
    """Load Fibonacci guideline targets and sigmas from ``config/scoring.yaml``."""
    data = _read_yaml(path)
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
        wave_b_vs_a=_parse_target_spec(fib["wave_b_vs_a"], "wave_b_vs_a"),
    )


__all__ = [
    "DEFAULT_SCORING_CONFIG_PATH",
    "FibonacciConfig",
    "FibonacciTargetSpec",
    "load_fibonacci_config",
]
