"""Read and validate label files (docs/contracts/label_format.md, schema_version 1 and 2).

File I/O lives here; the checks themselves are pure (``elliottlens.labels.checks``).
v1 files are converted to v2 on import as the contract's "v1 → v2 farkları" section says:
free-text ``degree`` → degree enum or ``None``, ``leading_diagonal`` / ``ending_diagonal`` →
``diagonal`` (R-DIA-2); each lossy step is reported as a warning, never as an error.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from elliottlens.data.loader import load_csv
from elliottlens.data.schema import OHLCV_COLUMNS, OHLCVSeries
from elliottlens.labels.checks import bars_by_time, check_counts, count_interval, parse_utc
from elliottlens.labels.intervals import (
    divides,
    interval_files,
    name_conflicts,
    nearest_lower,
    whole_upper_candles,
)
from elliottlens.labels.nesting import check_inner_counts
from elliottlens.labels.types import (
    WAVE_DEGREES,
    IntervalCandles,
    LabelCount,
    LabelFile,
    LabelImportError,
    LabelIssue,
    LabelPivot,
)
from elliottlens.parser.lower_tf import (
    LowerTimeframeError,
    LowerTimeframeInput,
    check_intervals,
    check_lower_candles,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
CONTRACTS = REPO_ROOT / "docs" / "contracts"
# The current contract (v2) and the kept v1 schema, keyed by ``schema_version``.
SCHEMA_PATHS: dict[int, Path] = {
    1: CONTRACTS / "label_format.v1.schema.json",
    2: CONTRACTS / "label_format.schema.json",
}
SUPPORTED_SCHEMA_VERSIONS: tuple[int, ...] = tuple(sorted(SCHEMA_PATHS))
SCHEMA_PATH = SCHEMA_PATHS[2]
# Contract "v1 → v2 farkları": the two v1 diagonal names become ``diagonal``.
V1_DIAGONAL_NAMES = frozenset({"leading_diagonal", "ending_diagonal"})
# Contract "Mum CSV'si": the header line is exactly this.
CANDLES_HEADER = ",".join(OHLCV_COLUMNS)
# Contract "Alt zaman dilimi CSV'si" (v2.1): unusable lower timeframe CSV (file, interval,
# alignment or consistency; the message carries the R-FRC-5 ``LOWER_*`` code).
LBL_LOWER = "LBL-LOWER"
# Contract "Alt zaman dilimi CSV'si" (P27.2): a bar's high/low within one price tick of its
# lower candles' extreme (warning; data consistency, not an Elliott rule).
LBL_LOWER_TICK = "LBL-LOWER-TICK"


@lru_cache(maxsize=len(SCHEMA_PATHS))
def _validator(version: int) -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATHS[version].read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _schema_version(doc: Any) -> int | None:
    version = doc.get("schema_version") if isinstance(doc, dict) else None
    # ``type(...) is int`` rejects ``True`` and ``"2"``; the contract's const is an integer.
    if type(version) is int and version in SCHEMA_PATHS:
        return version
    return None


def normalize_v1_degree(text: str) -> str | None:
    """Map a v1 free-text degree to the v2 enum, or ``None`` when it matches no degree.

    Contract "v1 → v2 farkları": case-insensitive; spaces and hyphens count as ``_``.
    """
    key = text.strip().lower().replace(" ", "_").replace("-", "_")
    return key if key in WAVE_DEGREES else None


def _convert_v1(doc: dict[str, Any], file_name: str) -> list[LabelIssue]:
    """Convert a schema-valid v1 document to v2 in place; return the conversion warnings."""
    warnings: list[LabelIssue] = []
    for count in doc["counts"]:
        count_id = count["id"]
        structure = count["root_structure"]
        if structure in V1_DIAGONAL_NAMES:
            count["root_structure"] = "diagonal"
            warnings.append(
                LabelIssue(
                    file_name,
                    "LBL-V1-DIAGONAL",
                    f"v1 root_structure '{structure}' -> 'diagonal' (R-DIA-2: öncü/bitiş "
                    "ayrımı v2'de yok)",
                    count_id,
                )
            )
        text = count["degree"]
        degree = normalize_v1_degree(text)
        count["degree"] = degree
        if degree is None:
            warnings.append(
                LabelIssue(
                    file_name,
                    "LBL-V1-DEGREE",
                    f"v1 degree '{text}' derece listesinde yok -> null",
                    count_id,
                )
            )
    return warnings


def upgrade_v1_document(
    doc: dict[str, Any], file_name: str
) -> tuple[dict[str, Any], tuple[LabelIssue, ...]]:
    """Return ``doc`` (schema_version 1) as a v2 document and the conversion warnings (P27.1).

    Pure: ``doc`` is not changed. The conversion is exactly the one the importer applies on read
    (contract "v1 → v2 farkları"); only ``schema_version`` becomes 2, key order is kept. Raises
    ``ValueError`` unless ``doc`` is a schema-valid v1 document and the result is schema-valid v2.
    """
    if _schema_version(doc) != 1:
        raise ValueError(f"{file_name}: schema_version 1 bekleniyordu")
    issues = _schema_issues(doc, file_name)
    if issues:
        raise ValueError("; ".join(map(str, issues)))
    upgraded: dict[str, Any] = json.loads(json.dumps(doc))
    warnings = _convert_v1(upgraded, file_name)
    upgraded["schema_version"] = 2
    issues = _schema_issues(upgraded, file_name)
    if issues:
        raise ValueError("; ".join(map(str, issues)))
    return upgraded, tuple(warnings)


def _schema_issues(doc: Any, file_name: str) -> list[LabelIssue]:
    version = _schema_version(doc)
    if version is None:
        found = doc.get("schema_version") if isinstance(doc, dict) else None
        supported = ", ".join(map(str, SUPPORTED_SCHEMA_VERSIONS))
        return [
            LabelIssue(
                file_name,
                "LBL-SCHEMA",
                f"schema_version: {found!r} desteklenmiyor (desteklenen: {supported})",
            )
        ]
    issues: list[LabelIssue] = []
    errors = sorted(
        _validator(version).iter_errors(doc), key=lambda e: (list(map(str, e.path)), e.message)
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


def _load_lower(
    doc: dict[str, Any], folder: Path, series: OHLCVSeries, file_name: str
) -> tuple[OHLCVSeries | None, list[LabelIssue], list[LabelIssue]]:
    """P25.4 (v2.1): the optional lower timeframe CSV, aligned and consistent (R-FRC-5).

    Returns ``(lower_series, errors, warnings)``. Without ``lower_candles_file`` nothing is
    read. Otherwise the lower interval must properly divide ``interval``, the CSV must load
    like the candle CSV, and every bar's high/low must match its lower candles' extremes
    (``check_lower_candles``, the engine's check). P27.2: within one price tick it is a
    ``LBL-LOWER-TICK`` warning per bar side (data consistency, not an Elliott rule); more is
    the ``LBL-LOWER`` error.
    """
    name = doc.get("lower_candles_file")
    if name is None:
        return None, [], []
    interval = doc["lower_interval"]
    try:
        check_intervals(doc["interval"], interval)
    except LowerTimeframeError as exc:
        return None, [LabelIssue(file_name, LBL_LOWER, f"{exc.code}: {exc.message}")], []
    lower, issues = _load_candles(folder / name, file_name)
    if lower is None:
        errors = [
            replace(issue, code=LBL_LOWER, message=f"lower_candles_file: {issue.message}")
            for issue in issues
        ]
        return None, errors, []
    try:
        check = check_lower_candles(replace(series, timeframe=doc["interval"]), lower, interval)
    except LowerTimeframeError as exc:
        return None, [LabelIssue(file_name, LBL_LOWER, f"{exc.code}: {exc.message}")], []
    warnings = [
        LabelIssue(file_name, LBL_LOWER_TICK, f"{m.code}: {m.message}")
        for m in check.tick_mismatches
    ]
    return replace(lower, timeframe=interval), [], warnings


@dataclass(frozen=True, slots=True)
class _Intervals:
    """The file's timeframes but its ``interval`` (v2.4) and the lower data of ``interval``."""

    others: tuple[IntervalCandles, ...]
    lower: LowerTimeframeInput | None
    errors: list[LabelIssue]
    warnings: list[LabelIssue]


def _load_intervals(
    doc: dict[str, Any],
    folder: Path,
    series: OHLCVSeries,
    lower: OHLCVSeries | None,
    file_name: str,
    *,
    ignore_lower: bool,
) -> _Intervals:
    """Load the CSV of every other timeframe (``candles_files``, v2.4) and pair them (R-FRC-5).

    ``lower``: the already loaded and checked v2.1 lower CSV. Every pair of timeframes of which
    one properly divides the other must agree (``check_lower_candles``; upper candles the smaller
    CSV covers only in part at its ends are left out). The nearest smaller timeframe of each is
    its lower data, the v2.1 ``lower_interval`` first for the file's own ``interval``.
    """
    main = doc["interval"]
    given = None if lower is None else doc["lower_interval"]
    errors: list[LabelIssue] = []
    warnings: list[LabelIssue] = []
    loaded: dict[str, OHLCVSeries] = {}
    for interval, name in interval_files(doc, ignore_lower=ignore_lower).items():
        if lower is not None and interval == given:
            loaded[interval] = lower
            continue
        other, issues = _load_candles(folder / name, file_name)
        errors.extend(
            replace(issue, message=f"candles_files[{interval}]: {issue.message}")
            for issue in issues
        )
        if other is not None:
            loaded[interval] = replace(other, timeframe=interval)
    if errors or ignore_lower:
        others = tuple(IntervalCandles(i, s) for i, s in loaded.items())
        return _Intervals(others, None, errors, warnings)

    by_interval = {**loaded, main: replace(series, timeframe=main)}
    lowers: dict[str, LowerTimeframeInput] = {}
    for upper_interval, upper in by_interval.items():
        nearest = nearest_lower(upper_interval, loaded)
        for lower_interval, candles in loaded.items():
            if not divides(lower_interval, upper_interval):
                continue
            if upper_interval == main and lower_interval == given:
                continue  # checked by ``_load_lower``
            part = whole_upper_candles(upper, candles, upper_interval, lower_interval)
            pair = f"{upper_interval}/{lower_interval}: "
            try:
                check = check_lower_candles(upper, part, lower_interval)
            except LowerTimeframeError as exc:
                errors.append(
                    LabelIssue(file_name, LBL_LOWER, f"{pair}{exc.code}: {exc.message}")
                )
                continue
            if lower_interval == nearest:
                warnings.extend(
                    LabelIssue(file_name, LBL_LOWER_TICK, f"{pair}{m.code}: {m.message}")
                    for m in check.tick_mismatches
                )
                if part.candles:
                    lowers[upper_interval] = LowerTimeframeInput(part, lower_interval)
    if lower is not None and given is not None:
        lowers[main] = LowerTimeframeInput(lower, given)
    return _Intervals(
        tuple(IntervalCandles(i, s, lowers.get(i)) for i, s in loaded.items()),
        lowers.get(main),
        errors,
        warnings,
    )


def inspect_label_file(
    path: Path, *, ignore_lower: bool = False
) -> tuple[tuple[LabelIssue, ...], LabelFile | None]:
    """Return ``(issues, label_file)``; ``label_file`` is ``None`` unless there are no issues.

    ``ignore_lower`` (P27): read the file as if it had no lower timeframe CSV: the CSV is not
    read and the ``lower_*`` fields are ``None``. Reproduces reports made before the lower data
    existed; new analyses use the lower data. A timeframe some count is drawn on (v2.4) is still
    read, for that count only.
    """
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

    schema_version = doc["schema_version"]
    warnings = _convert_v1(doc, file_name) if schema_version == 1 else []

    series, candle_issues = _load_candles(path.parent / doc["candles_file"], file_name)
    if series is None:
        return tuple(candle_issues), None

    conflicts = name_conflicts(doc)
    if conflicts:
        return tuple(LabelIssue(file_name, "LBL-CANDLES", text) for text in conflicts), None
    lower_series = None
    if not ignore_lower:
        lower_series, lower_issues, lower_warnings = _load_lower(
            doc, path.parent, series, file_name
        )
        if lower_issues:
            return tuple(lower_issues), None
        warnings.extend(lower_warnings)
    intervals = _load_intervals(
        doc, path.parent, series, lower_series, file_name, ignore_lower=ignore_lower
    )
    if intervals.errors:
        return tuple(intervals.errors), None
    warnings.extend(intervals.warnings)
    other_series = {item.interval: item.series for item in intervals.others}

    issues = check_counts(doc, series, file_name, other_series)
    if issues:
        return issues, None
    # P32.2: a null degree on an inner count link is a warning, not an error (P32 decision 3).
    warnings.extend(check_inner_counts(doc["counts"], WAVE_DEGREES, file_name)[1])

    bars = {
        interval: bars_by_time(candles)
        for interval, candles in {**other_series, doc["interval"]: series}.items()
    }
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
                    bar=bars[count_interval(count, doc["interval"])][parse_utc(pivot["time"])],
                )
                for pivot in count["pivots"]
            ),
            note=count["note"],
            interval=count.get("interval"),
        )
        for count in doc["counts"]
    )
    lower = intervals.lower
    label_file = LabelFile(
        path=path,
        symbol=doc["symbol"],
        interval=doc["interval"],
        candles_file=doc["candles_file"],
        labeler=doc["labeler"],
        created_at=parse_utc(doc["created_at"]),
        counts=counts,
        series=series,
        schema_version=schema_version,
        warnings=tuple(warnings),
        lower_interval=None if lower is None else lower.interval,
        lower_candles_file=None if lower is None else interval_files(doc)[lower.interval],
        lower_series=None if lower is None else lower.series,
        other_intervals=intervals.others,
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
    """Load a label file with its candles; raise ``LabelImportError`` listing all issues.

    v1 files come back converted to v2; ``LabelFile.warnings`` lists each conversion.
    """
    issues, label_file = inspect_label_file(Path(path))
    if issues or label_file is None:
        raise LabelImportError(issues)
    return label_file


__all__ = [
    "CANDLES_HEADER",
    "LBL_LOWER",
    "LBL_LOWER_TICK",
    "SCHEMA_PATH",
    "SCHEMA_PATHS",
    "SUPPORTED_SCHEMA_VERSIONS",
    "V1_DIAGONAL_NAMES",
    "WAVE_DEGREES",
    "inspect_label_file",
    "load_label_file",
    "normalize_v1_degree",
    "upgrade_v1_document",
    "validate_label_file",
]
