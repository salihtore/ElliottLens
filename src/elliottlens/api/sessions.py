"""In-memory live analysis sessions for crypto-chart (P20.1).

ElliottLens does not fetch market data: the client creates a session with its closed candles
and then appends each newly closed candle. A candle is accepted only when it is closed
(``closed`` is not false and its open time + interval is not after the server clock) and it
continues the session without a gap (``validate_ohlcv`` codes). A refused batch leaves the
session unchanged. P24.1: re-sent candles identical to the session's are skipped (idempotent). Sessions live in memory, expire after ``ttl_seconds`` without access and
their number and size are capped.
"""

from __future__ import annotations

import os
import re
import threading
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal

from elliottlens.api.cache import StructureCache
from elliottlens.api.incremental import IncrementalAnalyzer, new_structure_cache
from elliottlens.api.models import (
    AnalyzeResponse,
    CandleIn,
    LiveCandleIn,
    SessionCreateRequest,
    SessionOut,
)
from elliottlens.api.service import StructuralAnalysis
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.data.validation import (
    TIMEFRAME_UNIT_SECONDS,
    DataIssue,
    OHLCVValidationError,
    validate_ohlcv,
)
from elliottlens.parser.lower_tf import (
    LOWER_CANDLES_INCONSISTENT,
    LOWER_CANDLES_MISALIGNED,
    LOWER_INTERVAL_NOT_DIVISOR,
    LowerTimeframeError,
    align_candles,
    check_intervals,
)

#: Defaults of ``SessionConfig`` (overridable with the ``ENV_*`` environment variables).
DEFAULT_SESSION_TTL_SECONDS: int = 1800
DEFAULT_MAX_SESSIONS: int = 32
DEFAULT_SESSION_MAX_CANDLES: int = 5000
ENV_SESSION_TTL_SECONDS = "ELLIOTTLENS_SESSION_TTL_SECONDS"
ENV_MAX_SESSIONS = "ELLIOTTLENS_MAX_SESSIONS"
ENV_SESSION_MAX_CANDLES = "ELLIOTTLENS_SESSION_MAX_CANDLES"

# Case-sensitive on purpose: "1M" (month) is not "1m" (minute) and is not supported.
INTERVAL_RE = re.compile(r"^([1-9]\d*)([smhdw])$")

#: ``validate_ohlcv`` codes that are a conflict with the session's sequence (HTTP 409), most
#: telling first: the error's top-level code is the first one present.
SEQUENCE_CODES: tuple[str, ...] = (
    "OUT_OF_ORDER",
    "DUPLICATE_TIMESTAMP",
    "MISSING_CANDLE",
    "IRREGULAR_INTERVAL",
)

#: Every ``SessionError`` code and its HTTP status (P20.6 contract: docs/contracts/analysis_api.md).
SESSION_ERROR_CODES: dict[str, int] = {
    "INVALID_INTERVAL": 422,
    "CANDLE_NOT_CLOSED": 422,
    "INVALID_CANDLE": 422,
    "SESSION_CANDLE_LIMIT": 422,
    "OUT_OF_ORDER": 409,
    "DUPLICATE_TIMESTAMP": 409,
    "MISSING_CANDLE": 409,
    "IRREGULAR_INTERVAL": 409,
    "SESSION_NOT_FOUND": 404,
    "SESSION_LIMIT_REACHED": 429,
    # R-FRC-5 (P25.3): lower timeframe candles (codes of ``LowerTimeframeError``).
    "LOWER_INTERVAL_INVALID": 422,
    "LOWER_INTERVAL_NOT_DIVISOR": 422,
    "LOWER_CANDLES_MISALIGNED": 422,
    "LOWER_CANDLES_INCONSISTENT": 422,
}

Clock = Callable[[], datetime]


def lower_session_error(exc: LowerTimeframeError) -> SessionError:
    """The ``SessionError`` of a coded lower timeframe error (R-FRC-5)."""
    if exc.code == LOWER_INTERVAL_NOT_DIVISOR:
        return SessionError(422, "LOWER_INTERVAL_NOT_DIVISOR", exc.message)
    if exc.code == LOWER_CANDLES_MISALIGNED:
        return SessionError(422, "LOWER_CANDLES_MISALIGNED", exc.message)
    if exc.code == LOWER_CANDLES_INCONSISTENT:
        return SessionError(422, "LOWER_CANDLES_INCONSISTENT", exc.message)
    return SessionError(422, "LOWER_INTERVAL_INVALID", exc.message)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _utc(ts: datetime) -> datetime:
    return ts.replace(tzinfo=UTC) if ts.tzinfo is None else ts.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class SessionConfig:
    """Session limits: TTL without access, number of sessions, candles per session."""

    ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS
    max_sessions: int = DEFAULT_MAX_SESSIONS
    max_candles: int = DEFAULT_SESSION_MAX_CANDLES

    @classmethod
    def from_env(cls) -> SessionConfig:
        """Read the limits from the environment; unset variables keep the defaults."""

        def read(name: str, default: int) -> int:
            value = os.environ.get(name)
            return int(value) if value else default

        return cls(
            ttl_seconds=read(ENV_SESSION_TTL_SECONDS, DEFAULT_SESSION_TTL_SECONDS),
            max_sessions=read(ENV_MAX_SESSIONS, DEFAULT_MAX_SESSIONS),
            max_candles=read(ENV_SESSION_MAX_CANDLES, DEFAULT_SESSION_MAX_CANDLES),
        )


class SessionError(Exception):
    """A refused session request: HTTP status, machine-readable code and per-candle issues."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        issues: Sequence[DataIssue] = (),
    ) -> None:
        super().__init__(f"[{code}] {message}")
        self.status = status
        self.code = code
        self.message = message
        self.issues = tuple(issues)

    def detail(self) -> dict[str, object]:
        """JSON ``detail`` body of the HTTP error."""
        return {
            "code": self.code,
            "message": self.message,
            "issues": [
                {"code": i.code, "index": i.index, "message": i.message} for i in self.issues
            ],
        }


def parse_interval(interval: str) -> timedelta:
    """Candle interval (``"5m"``, ``"1h"``, ``"1d"``...) as a duration.

    Raises:
        SessionError: ``INVALID_INTERVAL`` (422) for anything else.
    """
    match = INTERVAL_RE.match(interval)
    if match is None:
        raise SessionError(
            422,
            "INVALID_INTERVAL",
            f"interval {interval!r} is not <count><s|m|h|d|w> (e.g. 5m, 1h, 1d)",
        )
    return timedelta(seconds=int(match.group(1)) * TIMEFRAME_UNIT_SECONDS[match.group(2)])


def _candle(c: CandleIn) -> Candle:
    return Candle(
        timestamp=_utc(c.timestamp),
        open=c.open,
        high=c.high,
        low=c.low,
        close=c.close,
        volume=c.volume,
    )


def check_closed(candles: Sequence[LiveCandleIn], step: timedelta, now: datetime) -> None:
    """Refuse candles that are not closed: ``closed`` false or open time + interval > now.

    Raises:
        SessionError: ``CANDLE_NOT_CLOSED`` (422), issue index = position in ``candles``.
    """
    issues = [
        DataIssue(
            code="CANDLE_NOT_CLOSED",
            index=i,
            message=(
                f"candle {_utc(c.timestamp).isoformat()} is not closed"
                + (" (closed=false)" if not c.closed else f" before {(_utc(c.timestamp) + step).isoformat()}")
            ),
        )
        for i, c in enumerate(candles)
        if not c.closed or _utc(c.timestamp) + step > now
    ]
    if issues:
        raise SessionError(422, "CANDLE_NOT_CLOSED", "only closed candles are accepted", issues)


def check_sequence(
    previous: Candle | None, candles: Sequence[CandleIn], interval: str, step: timedelta
) -> None:
    """Validate ``candles`` (after ``previous``, the session's last candle) with ``validate_ohlcv``.

    Issue indexes are positions in ``candles``.

    Raises:
        SessionError: 409 with the first ``SEQUENCE_CODES`` code present (out of order,
            duplicate, gap), else ``INVALID_CANDLE`` (422) for bad OHLC values.
    """
    head = () if previous is None else (previous,)
    series = OHLCVSeries(candles=(*head, *map(_candle, candles)), timeframe=interval)
    try:
        validate_ohlcv(series, expected_interval=step, check_gaps=True)
    except OHLCVValidationError as exc:
        shift = len(head)
        issues = [
            DataIssue(i.code, None if i.index is None else i.index - shift, i.message)
            for i in exc.issues
        ]
        codes = {i.code for i in issues}
        for code in SEQUENCE_CODES:
            if code in codes:
                raise SessionError(409, code, "candles do not continue the session", issues) from exc
        raise SessionError(422, "INVALID_CANDLE", "invalid OHLC values", issues) from exc


def lower_session_step(interval: str, lower_interval: str | None) -> timedelta | None:
    """Duration of the session's lower interval (R-FRC-5), ``None`` without one.

    Raises:
        SessionError: ``LOWER_INTERVAL_INVALID`` / ``LOWER_INTERVAL_NOT_DIVISOR`` (422).
    """
    if lower_interval is None:
        return None
    try:
        return check_intervals(interval, lower_interval)[1]
    except LowerTimeframeError as exc:
        raise lower_session_error(exc) from exc


def check_lower_consistency(
    interval: str,
    candles: Sequence[CandleIn],
    lower_interval: str,
    lower_candles: Sequence[CandleIn],
) -> None:
    """R-FRC-5: the lower candles fit the analyzed ones (grid, high/low equality).

    Raises:
        SessionError: ``LOWER_CANDLES_MISALIGNED`` / ``LOWER_CANDLES_INCONSISTENT`` (422).
    """
    upper = OHLCVSeries(candles=tuple(map(_candle, candles)), timeframe=interval)
    lower = OHLCVSeries(candles=tuple(map(_candle, lower_candles)), timeframe=lower_interval)
    try:
        align_candles(upper, lower, lower_interval)
    except LowerTimeframeError as exc:
        raise lower_session_error(exc) from exc


def replayed_count(
    session_candles: Sequence[CandleIn], candles: Sequence[CandleIn], step: timedelta
) -> tuple[int, Candle | None]:
    """P24.1: how many leading ``candles`` the session already holds, identical (idempotent).

    A batch whose first candle has the timestamp of a session candle is a replay (e.g. the
    client re-sends after a lost response). Its leading candles up to the session's last one
    must equal the session's candles (same timestamp and OHLCV); they are skipped and only the
    rest is appended. Returns ``(count, previous)``: ``previous`` is the session candle before
    the batch, the start of the batch's sequence check. A batch that is no replay returns
    ``(0, last session candle)``, unchanged pre-1.5 behavior.

    Raises:
        SessionError: ``DUPLICATE_TIMESTAMP`` (409) when a replayed candle's values differ.
    """
    last = _candle(session_candles[-1])
    first = _utc(candles[0].timestamp)
    offset = first - _utc(session_candles[0].timestamp)
    if first > last.timestamp or offset < timedelta(0) or offset % step:
        return 0, last
    start = offset // step
    if _utc(session_candles[start].timestamp) != first:
        return 0, last
    overlap = min(len(candles), len(session_candles) - start)
    issues = [
        DataIssue(
            code="DUPLICATE_TIMESTAMP",
            index=i,
            message=(
                f"candle {_utc(candles[i].timestamp).isoformat()} is already in the session "
                "with other values"
            ),
        )
        for i in range(overlap)
        if _candle(candles[i]) != _candle(session_candles[start + i])
    ]
    if issues:
        raise SessionError(
            409, "DUPLICATE_TIMESTAMP", "candles differ from the session's candles", issues
        )
    return overlap, None if start == 0 else _candle(session_candles[start - 1])


@dataclass(slots=True)
class LiveSession:
    """One client's candle stream and its analysis options."""

    session_id: str
    symbol: str
    interval: str
    step: timedelta
    pivot_scale: int | None
    analysis_mode: Literal["recent", "full"]
    max_depth: int
    top_k: int
    candles: list[CandleIn]
    last_access: datetime
    lock: threading.Lock = field(default_factory=threading.Lock)
    _analyzer: IncrementalAnalyzer | None = None
    _analysis: tuple[tuple[int, int], AnalyzeResponse] | None = None

    cache: StructureCache[StructuralAnalysis] | None = None
    # R-FRC-5 (P25.3): lower timeframe of the session (``None`` = none).
    lower_interval: str | None = None
    lower_step: timedelta | None = None
    lower_candles: list[CandleIn] = field(default_factory=list)

    @property
    def analyzer(self) -> IncrementalAnalyzer:
        """P20.2: reuses the structure while no new pivot is confirmed (P20.4: shared cache)."""
        if self._analyzer is None:
            self._analyzer = IncrementalAnalyzer(
                symbol=self.symbol,
                interval=self.interval,
                pivot_scale=self.pivot_scale,
                analysis_mode=self.analysis_mode,
                max_depth=self.max_depth,
                top_k=self.top_k,
                cache=self.cache,
                lower_interval=self.lower_interval,
            )
        return self._analyzer

    @property
    def _lower(self) -> list[CandleIn] | None:
        """Lower candles passed to the analysis (``None`` when the session has none)."""
        return self.lower_candles if self.lower_candles else None

    @property
    def _state(self) -> tuple[int, int]:
        return len(self.candles), len(self.lower_candles)

    def structure_changed(self) -> bool:
        """P24.5: the next ``analysis()`` rebuilds the structure (new pivot, N or first call).

        Compared with the session's last analysis, not its last append: a change stays
        pending (true) until analyzed. Only the pivot levels are computed.
        """
        if self._analysis is not None and self._analysis[0] == self._state:
            return False  # the current candles are already analyzed (memoized)
        try:
            return self.analyzer.structure_changed(self.candles, self._lower)
        except LowerTimeframeError as exc:
            raise lower_session_error(exc) from exc

    def analysis(self) -> AnalyzeResponse:
        """Analysis of the current candles (equal to ``POST /analyze``); memoized per length."""
        state = self._state
        if self._analysis is None or self._analysis[0] != state:
            try:
                result = self.analyzer.analyze(self.candles, self._lower)
            except LowerTimeframeError as exc:
                raise lower_session_error(exc) from exc
            self._analysis = (state, result)
        return self._analysis[1]


def _plain(c: LiveCandleIn) -> CandleIn:
    return CandleIn.model_validate(c.model_dump(exclude={"closed"}))


class SessionStore:
    """Thread-safe in-memory sessions with TTL and size limits."""

    def __init__(
        self,
        config: SessionConfig | None = None,
        *,
        clock: Clock = _utc_now,
        cache: StructureCache[StructuralAnalysis] | None = None,
    ) -> None:
        self.config = config or SessionConfig()
        self._clock = clock
        # P20.4: structural analyses shared by every session (limit ELLIOTTLENS_CACHE_MAX_MB).
        self.cache = cache if cache is not None else new_structure_cache()
        self._sessions: dict[str, LiveSession] = {}
        self._lock = threading.Lock()

    def _now(self) -> datetime:
        return _utc(self._clock())

    def _expired(self, session: LiveSession, now: datetime) -> bool:
        return now - session.last_access > timedelta(seconds=self.config.ttl_seconds)

    def _sweep(self, now: datetime) -> None:
        for sid in [s for s, v in self._sessions.items() if self._expired(v, now)]:
            del self._sessions[sid]

    def _check_size(self, count: int, factor: int = 1) -> None:
        """``factor``: lower candles per analyzed candle (R-FRC-5 lower list, else 1)."""
        limit = self.config.max_candles * factor
        if count > limit:
            raise SessionError(
                422,
                "SESSION_CANDLE_LIMIT",
                f"a session holds at most {limit} candles, got {count}",
            )

    def _lower_batch(
        self,
        session_lower: Sequence[CandleIn],
        candles: Sequence[LiveCandleIn],
        lower_interval: str,
        lower_step: timedelta,
        factor: int,
    ) -> list[CandleIn]:
        """New lower candles of a batch (R-FRC-5): closed, idempotent replay, in sequence."""
        check_closed(candles, lower_step, self._now())
        plain = [_plain(c) for c in candles]
        replayed, previous = (
            replayed_count(session_lower, plain, lower_step) if session_lower else (0, None)
        )
        new = plain[replayed:]
        self._check_size(len(session_lower) + len(new), factor)
        check_sequence(previous, plain, lower_interval, lower_step)
        return new

    def out(self, session: LiveSession) -> SessionOut:
        """Public state of ``session`` (P24.5: with ``structure_changed``)."""
        with session.lock:
            structure_changed = session.structure_changed()
        return SessionOut(
            structure_changed=structure_changed,
            session_id=session.session_id,
            symbol=session.symbol,
            interval=session.interval,
            pivot_scale="auto" if session.pivot_scale is None else session.pivot_scale,
            analysis_mode=session.analysis_mode,
            candle_count=len(session.candles),
            last_timestamp=_utc(session.candles[-1].timestamp),
            expires_at=session.last_access + timedelta(seconds=self.config.ttl_seconds),
        )

    def create(self, request: SessionCreateRequest) -> LiveSession:
        """Validate the initial candles and open a session.

        Raises:
            SessionError: interval, unclosed/out-of-order/invalid candles, size or count limit.
        """
        now = self._now()
        step = parse_interval(request.interval)
        self._check_size(len(request.candles))
        check_closed(request.candles, step, now)
        candles = [_plain(c) for c in request.candles]
        check_sequence(None, candles, request.interval, step)
        lower_step = lower_session_step(request.interval, request.lower_interval)
        if request.lower_candles and lower_step is None:
            raise SessionError(
                422, "LOWER_INTERVAL_INVALID", "R-FRC-5: lower candles need a lower_interval"
            )
        lower: list[CandleIn] = []
        if request.lower_candles and request.lower_interval and lower_step is not None:
            lower = self._lower_batch(
                [], request.lower_candles, request.lower_interval, lower_step, step // lower_step
            )
            check_lower_consistency(
                request.interval, candles, request.lower_interval, lower
            )
        session = LiveSession(
            session_id=uuid.uuid4().hex,
            symbol=request.symbol,
            interval=request.interval,
            step=step,
            pivot_scale=None if request.pivot_scale == "auto" else request.pivot_scale,
            analysis_mode=request.analysis_mode,
            max_depth=request.max_depth,
            top_k=request.top_k,
            candles=candles,
            last_access=now,
            cache=self.cache,
            lower_interval=request.lower_interval,
            lower_step=lower_step,
            lower_candles=lower,
        )
        with self._lock:
            self._sweep(now)
            if len(self._sessions) >= self.config.max_sessions:
                raise SessionError(
                    429,
                    "SESSION_LIMIT_REACHED",
                    f"at most {self.config.max_sessions} sessions; delete one or wait for expiry",
                )
            self._sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> LiveSession:
        """The live session ``session_id`` (access refreshes its TTL).

        Raises:
            SessionError: ``SESSION_NOT_FOUND`` (404), also for an expired session.
        """
        now = self._now()
        with self._lock:
            self._sweep(now)
            session = self._sessions.get(session_id)
            if session is None:
                raise SessionError(
                    404, "SESSION_NOT_FOUND", f"session {session_id!r} not found or expired"
                )
            session.last_access = now
            return session

    def append(
        self,
        session_id: str,
        candles: Sequence[LiveCandleIn],
        lower_candles: Sequence[LiveCandleIn] | None = None,
    ) -> LiveSession:
        """Append closed candles that continue the session; all-or-nothing.

        P24.1: leading candles identical to the session's (same timestamp and OHLCV) are
        skipped, so re-sending a batch is idempotent; the whole batch is still validated as
        one sequence and nothing changes if any candle is refused.

        R-FRC-5 (P25.3): ``lower_candles`` follow the same rules on the session's lower
        timeframe, and the lower candles must stay consistent with the analyzed ones; the
        upper and lower batches are accepted or refused together.

        Raises:
            SessionError: unknown session, unclosed/out-of-order/invalid candles, a replayed
                candle with other values (``DUPLICATE_TIMESTAMP``), size limit, lower
                timeframe codes (``LOWER_*``).
        """
        session = self.get(session_id)
        with session.lock:
            check_closed(candles, session.step, self._now())
            plain = [_plain(c) for c in candles]
            replayed, previous = replayed_count(session.candles, plain, session.step)
            new = plain[replayed:]
            self._check_size(len(session.candles) + len(new))
            check_sequence(previous, plain, session.interval, session.step)
            new_lower: list[CandleIn] = []
            if lower_candles:
                if session.lower_interval is None or session.lower_step is None:
                    raise SessionError(
                        422,
                        "LOWER_INTERVAL_INVALID",
                        "R-FRC-5: the session was created without lower_interval",
                    )
                new_lower = self._lower_batch(
                    session.lower_candles,
                    lower_candles,
                    session.lower_interval,
                    session.lower_step,
                    session.step // session.lower_step,
                )
            if session.lower_interval is not None and (session.lower_candles or new_lower):
                check_lower_consistency(
                    session.interval,
                    [*session.candles, *new],
                    session.lower_interval,
                    [*session.lower_candles, *new_lower],
                )
            session.candles.extend(new)
            session.lower_candles.extend(new_lower)
        return session

    def analysis(self, session_id: str) -> AnalyzeResponse:
        """Analysis of the session's current candles (``POST /analyze`` result)."""
        session = self.get(session_id)
        with session.lock:
            return session.analysis()

    def delete(self, session_id: str) -> None:
        """Close the session.

        Raises:
            SessionError: ``SESSION_NOT_FOUND`` (404).
        """
        self.get(session_id)
        with self._lock:
            self._sessions.pop(session_id, None)

    def close(self, session_id: str) -> None:
        """P24.2: close the session if it exists; unknown or expired ids are no error.

        Idempotent, for ``navigator.sendBeacon`` on tab close (the client sees no response).
        """
        with self._lock:
            self._sweep(self._now())
            self._sessions.pop(session_id, None)


__all__ = [
    "DEFAULT_MAX_SESSIONS",
    "DEFAULT_SESSION_MAX_CANDLES",
    "DEFAULT_SESSION_TTL_SECONDS",
    "SESSION_ERROR_CODES",
    "LiveSession",
    "SessionConfig",
    "SessionError",
    "SessionStore",
    "check_closed",
    "check_sequence",
    "parse_interval",
    "replayed_count",
]
