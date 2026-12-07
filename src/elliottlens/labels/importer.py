"""Read and validate label files (docs/contracts/label_format.md, schema_version 1).

File I/O lives here; the checks themselves are pure (``elliottlens.labels.checks``).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from elliottlens.data.loader import load_csv
from elliottlens.data.schema import OHLCV_COLUMNS, OHLCVSeries
from elliottlens.labels.checks import check_counts, parse_utc
from elliottlens.labels.types import (
    LabelCount,
    LabelFile,
    LabelImportError,
    LabelIssue,
    LabelPivot,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
# Contract v1 (P17); v2 reading is P18.3.
SCHEMA_PATH = REPO_ROOT / "docs" / "contracts" / "label_format.v1.schema.json"
# Contract "Mum CSV'si": the header line is exactly this.
CANDLES_HEADER = ",".join(OHLCV_COLUMNS)


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _schema_issues(doc: Any, file_name: str) -> list[LabelIssue]:
    issues: list[LabelIssue] = []
    errors = sorted(
        _validator().iter_errors(doc), key=lambda e: (list(map(str, e.path)), e.message)
    )
    for error in errors:
        path = list(error.absolute_path)
        count_id: str | None = None
        pivot_index: int | None = None
        label: str | None = None
        if len(path) >= 2 and path[0] == "counts" and isinstance(path[1], int):
            count = doc["counts"][path[1]]
            if isinstance(count, dict) and isinstance(count.get("id"), str):
                count_id = count["id"]
            else:
                count_id = f"counts[{path[1]}]"
            if len(path) >= 4 and path[2] == "pivots" and isinstance(path[3], int):
                pivot_index = path[3]
                pivot = count["pivots"][pivot_index] if isinstance(count, dict) else None
                if isinstance(pivot, dict) and isinstance(pivot.get("label"), str):
                    label = pivot["label"]
        location = "/".join(map(str, path)) or "(kök)"
        issues.append(
            LabelIssue(
                file_name,
                "LBL-SCHEMA",
                f"{location}: {error.message}",
                count_id,
                pivot_index,
                label,
            )
        )
    return issues


def _load_candles(csv_path: Path, file_name: str) -> tuple[OHLCVSeries | None, list[LabelIssue]]:
    def fail(message: str) -> tuple[None, list[LabelIssue]]:
        return None, [LabelIssue(file_name, "LBL-CANDLES", message)]

    if not csv_path.is_file():
        return fail(f"candles_file '{csv_path.name}' bulunamadı ({csv_path.parent})")
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        header = handle.readline().rstrip("\r\n")
    if header != CANDLES_HEADER:
        return fail(f"'{csv_path.name}' başlığı '{header}', beklenen '{CANDLES_HEADER}'")
    try:
        series = load_csv(csv_path, check_gaps=False)
    except ValueError as exc:
        return fail(f"'{csv_path.name}' okunamadı: {exc}")
    return series, []


def inspect_label_file(path: Path) -> tuple[tuple[LabelIssue, ...], LabelFile | None]:
    """Return ``(issues, label_file)``; ``label_file`` is ``None`` unless there are no issues."""
    file_name = path.name
    if not path.is_file():
        return (LabelIssue(file_name, "LBL-FILE", f"etiket dosyası bulunamadı: {path}"),), None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return (LabelIssue(file_name, "LBL-FILE", f"JSON okunamadı: {exc}"),), None

    schema_issues = _schema_issues(doc, file_name)
    if schema_issues:
        return tuple(schema_issues), None

    series, candle_issues = _load_candles(path.parent / doc["candles_file"], file_name)
    if series is None:
        return tuple(candle_issues), None

    issues = check_counts(doc, series, file_name)
    if issues:
        return issues, None

    bar_by_time = {candle.timestamp: index for index, candle in enumerate(series.candles)}
    counts = tuple(
        LabelCount(
            id=count["id"],
            root_structure=count["root_structure"],
            degree=count["degree"],
            confidence=count["confidence"],
            is_primary=count["is_primary"],
            parent_id=count["parent_id"],
            parent_label=count["parent_label"],
            pivots=tuple(
                LabelPivot(
                    time=parse_utc(pivot["time"]),
                    price=float(pivot["price"]),
                    kind=pivot["kind"],
                    label=pivot["label"],
                    bar=bar_by_time[parse_utc(pivot["time"])],
                )
                for pivot in count["pivots"]
            ),
            note=count["note"],
        )
        for count in doc["counts"]
    )
    label_file = LabelFile(
        path=path,
        symbol=doc["symbol"],
        interval=doc["interval"],
        candles_file=doc["candles_file"],
        labeler=doc["labeler"],
        created_at=parse_utc(doc["created_at"]),
        counts=counts,
        series=series,
    )
    return (), label_file


def validate_label_file(path: str | Path) -> tuple[LabelIssue, ...]:
    """Return every contract issue of a label file (empty tuple when valid).

    Checks, in order: JSON schema (stops on failure), ``candles_file`` next to the JSON
    (header and OHLC validity), then per-count label order, chronology, time → bar
    mapping, price = high/low, H/L kind and alternation, and parent/child alignment.
    """
    issues, _ = inspect_label_file(Path(path))
    return issues


def load_label_file(path: str | Path) -> LabelFile:
    """Load a label file with its candles; raise ``LabelImportError`` listing all issues."""
    issues, label_file = inspect_label_file(Path(path))
    if issues or label_file is None:
        raise LabelImportError(issues)
    return label_file


__all__ = [
    "CANDLES_HEADER",
    "SCHEMA_PATH",
    "inspect_label_file",
    "load_label_file",
    "validate_label_file",
]
