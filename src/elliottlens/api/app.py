"""FastAPI application factory and HTTP endpoints for ElliottLens."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware

import elliottlens
from elliottlens.api.models import (
    API_SCHEMA_VERSION,
    AnalyzeRequest,
    AnalyzeResponse,
    CandlesAppendRequest,
    HealthResponse,
    LabelCheckCountOut,
    LabelCheckIssueOut,
    LabelCheckLegOut,
    LabelCheckLegSummaryOut,
    LabelCheckPivotOut,
    LabelCheckRequest,
    LabelCheckResponse,
    ReviewDecisionRequest,
    ReviewDecisionResponse,
    SessionCreateRequest,
    SessionOut,
)
from elliottlens.api.selection import SelectionError
from elliottlens.api.service import run_analysis
from elliottlens.api.sessions import SessionConfig, SessionError, SessionStore
from elliottlens.api.store import CountStore, InMemoryCountStore, JsonFileCountStore
from elliottlens.data.validation import OHLCVValidationError
from elliottlens.labeling import SQLiteLabelStore
from elliottlens.parser.lower_tf import LowerTimeframeError

#: CORS origins allowed to call the API (P20.6): comma-separated list, "*" = any origin.
ENV_CORS_ORIGINS = "ELLIOTTLENS_CORS_ORIGINS"
DEFAULT_CORS_ORIGINS = "*"

#: P22.2: ``?include_candles=false`` returns ``candles: []`` (every other field unchanged).
IncludeCandles = Annotated[
    bool,
    Query(
        description=(
            "false: the response carries `candles: []` (the client already holds its candles); "
            "every other field is identical to `true`. Default true."
        ),
    ),
]


def with_candles(result: AnalyzeResponse, include_candles: bool) -> AnalyzeResponse:
    """P22.2: ``result`` as is, or a copy with ``candles: []`` (``result`` is never changed)."""
    return result if include_candles else result.model_copy(update={"candles": []})


#: ``candles_file`` of a checked label file: a plain CSV file name (no directory part).
SAFE_CSV_NAME = re.compile(r"^[A-Za-z0-9._-]+\.csv$")
#: CSV name used when the label file names none or an unsafe one (its import then fails).
FALLBACK_CSV_NAME = "candles.csv"
#: Same for ``lower_candles_file`` (P25.4, label format v2.1).
FALLBACK_LOWER_CSV_NAME = "lower_candles.csv"


def _safe_csv_name(name: object, fallback: str) -> str:
    """``name`` when it is a plain ``*.csv`` file name, else ``fallback``."""
    return name if isinstance(name, str) and SAFE_CSV_NAME.match(name) else fallback


def _interval_csvs(request: LabelCheckRequest) -> dict[str, str]:
    """CSV name -> text of ``candles_csvs``, for the timeframes ``candles_files`` names.

    An unsafe name or a timeframe the label file does not name is left out; the import then
    reports the missing CSV (``LBL-CANDLES``) or the name (``LBL-SCHEMA``).
    """
    names = request.label_file.get("candles_files")
    if not isinstance(names, dict) or request.candles_csvs is None:
        return {}
    return {
        names[interval]: text
        for interval, text in request.candles_csvs.items()
        if isinstance(names.get(interval), str) and SAFE_CSV_NAME.match(names[interval])
    }


def check_label_request(request: LabelCheckRequest) -> LabelCheckResponse:
    """Run ``check_label_file`` on the posted label file and CSV text (temporary directory).

    The label file is written as sent; the CSV is written under its ``candles_file`` name only
    when that is a plain ``*.csv`` file name (otherwise under ``FALLBACK_CSV_NAME``, so the
    import reports ``LBL-CANDLES`` or ``LBL-SCHEMA``). P25.4: ``lower_candles_csv`` is written
    the same way under ``lower_candles_file`` (fallback ``FALLBACK_LOWER_CSV_NAME``, then the
    import reports ``LBL-LOWER`` or ``LBL-SCHEMA``). 1.10 (v2.4): ``candles_csvs`` are written
    under their ``candles_files`` names (``_interval_csvs``). 1.11 (P35): ``strict`` selects
    the engine's verification of the legs. Nothing outside the directory is read.
    """
    # Imported here, not at module level: labels.audit -> api.service -> api/__init__ -> api.app
    # would otherwise import labels.check -> labels.audit half loaded (P27, import cycle).
    from elliottlens.labels.check import check_label_file

    csv_name = _safe_csv_name(request.label_file.get("candles_file"), FALLBACK_CSV_NAME)
    lower_name = _safe_csv_name(
        request.label_file.get("lower_candles_file"), FALLBACK_LOWER_CSV_NAME
    )
    with tempfile.TemporaryDirectory(prefix="elliottlens-label-") as folder:
        root = Path(folder)
        json_path = root / "label.json"
        json_path.write_text(json.dumps(request.label_file), encoding="utf-8")
        for name, text in _interval_csvs(request).items():
            (root / name).write_text(text, encoding="utf-8", newline="")
        if request.lower_candles_csv is not None and lower_name != csv_name:
            (root / lower_name).write_text(
                request.lower_candles_csv, encoding="utf-8", newline=""
            )
        (root / csv_name).write_text(request.candles_csv, encoding="utf-8", newline="")
        result = check_label_file(json_path, strict=request.strict)
    return LabelCheckResponse(
        ok=result.ok,
        strict=result.strict,
        leg_summary=LabelCheckLegSummaryOut(
            user=result.leg_summary.user,
            label=result.leg_summary.label,
            engine=result.leg_summary.engine,
            rejected=result.leg_summary.rejected,
        ),
        short_leg_min_candles=result.short_leg_min_candles,
        issues=[
            LabelCheckIssueOut(
                severity=item.severity,
                code=item.code,
                message=item.message,
                count_id=item.count_id,
                label=item.label,
                leg_index=item.leg_index,
                base_scale=item.base_scale,
            )
            for item in result.items
        ],
        legs=[
            LabelCheckLegOut(
                count_id=leg.count_id,
                label=leg.label,
                leg_index=leg.leg_index,
                source=leg.source,
                verified=leg.verified,
                audit=leg.audit,
                base_scale=leg.base_scale,
                inner_count_id=leg.inner_count_id,
            )
            for leg in result.legs
        ],
        counts=[
            LabelCheckCountOut(
                count_id=count.count_id,
                interval=count.interval,
                pivots=[
                    LabelCheckPivotOut(
                        label=pivot.label,
                        kind=pivot.kind,
                        time=pivot.time,
                        price=pivot.price,
                        normalized_time=pivot.normalized_time,
                        normalized_price=pivot.normalized_price,
                    )
                    for pivot in count.pivots
                ],
            )
            for count in result.counts
        ],
    )


def cors_origins_from_env() -> list[str]:
    """Allowed CORS origins from ``ELLIOTTLENS_CORS_ORIGINS`` (default ``["*"]``)."""
    raw = os.environ.get(ENV_CORS_ORIGINS) or DEFAULT_CORS_ORIGINS
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins or [DEFAULT_CORS_ORIGINS]


def _default_store() -> CountStore:
    counts_dir = os.environ.get("ELLIOTTLENS_COUNTS_DIR")
    if counts_dir:
        return JsonFileCountStore(Path(counts_dir))
    return InMemoryCountStore()


def _default_label_store() -> SQLiteLabelStore:
    database_path = os.environ.get("ELLIOTTLENS_LABELS_DB")
    if database_path:
        return SQLiteLabelStore(database_path)
    return SQLiteLabelStore(Path(__file__).resolve().parents[3] / "data" / "labels.sqlite3")


def create_app(
    *,
    store: CountStore | None = None,
    review_store: SQLiteLabelStore | None = None,
    sessions: SessionStore | None = None,
    cors_origins: Sequence[str] | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance.

    ``sessions`` holds the live analysis sessions (P20.1); by default an in-memory store with
    limits from the environment (``SessionConfig.from_env``). ``cors_origins`` defaults to
    ``cors_origins_from_env()`` (P20.6).
    """
    active_store = store if store is not None else _default_store()
    active_review_store = review_store if review_store is not None else _default_label_store()
    live = sessions if sessions is not None else SessionStore(SessionConfig.from_env())
    jobs: dict[str, dict[str, object]] = {}
    jobs_lock = threading.Lock()

    application = FastAPI(
        title="ElliottLens API",
        version=API_SCHEMA_VERSION,
        description="Rule-based Elliott Wave analysis service",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(cors_origins) if cors_origins is not None else cors_origins_from_env(),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        # P25.3 (crypto-chart request 8): package version and API schema version.
        return HealthResponse(status="ok", version=elliottlens.__version__)

    @application.post("/labels/check", response_model=LabelCheckResponse)
    def labels_check(request: LabelCheckRequest) -> LabelCheckResponse:
        """P25.3 (crypto-chart request 9): ``check_label`` findings of one label file."""
        return check_label_request(request)

    @application.post("/analyze", response_model=AnalyzeResponse)
    def analyze(request: AnalyzeRequest, include_candles: IncludeCandles = True) -> AnalyzeResponse:
        try:
            result = run_analysis(request)
        except (LowerTimeframeError, SelectionError) as exc:
            # R-FRC-5 (P25.3): unusable lower candles, same detail shape as session errors.
            # P36.2: likewise a selection that cannot be analyzed.
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"code": exc.code, "message": exc.message, "issues": []},
            ) from exc
        except OHLCVValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "message": str(exc),
                    "issues": [
                        {"code": issue.code, "index": issue.index, "message": issue.message}
                        for issue in exc.issues
                    ],
                },
            ) from exc
        active_store.save(result)
        active_review_store.save_count(result.count_id, result.model_dump_json())
        return with_candles(result, include_candles)

    @application.post("/analysis-jobs", status_code=status.HTTP_202_ACCEPTED)
    def start_analysis_job(request: AnalyzeRequest) -> dict[str, str]:
        job_id = uuid.uuid4().hex
        job: dict[str, object] = {
            "job_id": job_id,
            "status": "running",
            "phase": "mumları_tarama",
            "processed_candles": 0,
            "total_candles": len(request.candles),
            "progress_percent": 0,
            "result": None,
            "error": None,
        }
        with jobs_lock:
            jobs[job_id] = job

        def update_progress(processed: int, total: int, phase: str) -> None:
            with jobs_lock:
                job.update(
                    processed_candles=processed,
                    total_candles=total,
                    progress_percent=round(processed * 100 / total) if total else 100,
                    phase=phase,
                )

        def work() -> None:
            try:
                result = run_analysis(request, progress_callback=update_progress)
                active_store.save(result)
                active_review_store.save_count(result.count_id, result.model_dump_json())
                with jobs_lock:
                    job.update(
                        status="completed",
                        phase="tamamlandı",
                        processed_candles=len(request.candles),
                        total_candles=len(request.candles),
                        progress_percent=100,
                        result=result.model_dump(mode="json"),
                    )
            except OHLCVValidationError as exc:
                with jobs_lock:
                    job.update(status="failed", phase="hata", error=str(exc))
            except Exception as exc:  # noqa: BLE001 - surface background failures in job state.
                with jobs_lock:
                    job.update(status="failed", phase="hata", error=str(exc))

        threading.Thread(target=work, daemon=True).start()
        return {"job_id": job_id}

    @application.get("/analysis-jobs/{job_id}")
    def get_analysis_job(job_id: str) -> dict[str, object]:
        with jobs_lock:
            job = jobs.get(job_id)
            if job is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Analysis job not found"
                )
            return dict(job)

    @application.get("/counts/{count_id}", response_model=AnalyzeResponse)
    def get_count(count_id: str) -> AnalyzeResponse:
        saved = active_store.get(count_id)
        if saved is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Count {count_id!r} not found",
            )
        return saved

    @application.post(
        "/counts/{count_id}/decision",
        response_model=ReviewDecisionResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def record_decision(count_id: str, request: ReviewDecisionRequest) -> ReviewDecisionResponse:
        saved = active_store.get(count_id)
        if saved is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Count {count_id!r} not found",
            )
        active_review_store.save_count(count_id, saved.model_dump_json())
        decision = active_review_store.record_decision(count_id, request.decision, request.reason)
        return ReviewDecisionResponse(
            decision_id=decision.decision_id,
            count_id=decision.count_id,
            decision=decision.decision,
            reason=decision.reason,
            created_at=decision.created_at,
        )

    # --- P20.1 live sessions (crypto-chart sends closed candles only) -----------------------

    def _session_http_error(exc: SessionError) -> HTTPException:
        return HTTPException(status_code=exc.status, detail=exc.detail())

    @application.post(
        "/sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED
    )
    def create_session(request: SessionCreateRequest) -> SessionOut:
        try:
            return live.out(live.create(request))
        except SessionError as exc:
            raise _session_http_error(exc) from exc

    @application.post("/sessions/{session_id}/candles", response_model=SessionOut)
    def append_candles(session_id: str, request: CandlesAppendRequest) -> SessionOut:
        try:
            return live.out(live.append(session_id, request.candles, request.lower_candles))
        except SessionError as exc:
            raise _session_http_error(exc) from exc

    @application.get("/sessions/{session_id}/analysis", response_model=AnalyzeResponse)
    def session_analysis(session_id: str, include_candles: IncludeCandles = True) -> AnalyzeResponse:
        try:
            return with_candles(live.analysis(session_id), include_candles)
        except SessionError as exc:
            raise _session_http_error(exc) from exc

    @application.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_session(session_id: str) -> Response:
        try:
            live.delete(session_id)
        except SessionError as exc:
            raise _session_http_error(exc) from exc
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @application.post("/sessions/{session_id}/close", status_code=status.HTTP_204_NO_CONTENT)
    def close_session(session_id: str) -> Response:
        """P24.2: close for ``navigator.sendBeacon`` (POST only); any body is ignored.

        Always 204, also for an unknown or expired session (idempotent).
        """
        live.close(session_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return application


app = create_app()

__all__ = [
    "DEFAULT_CORS_ORIGINS",
    "ENV_CORS_ORIGINS",
    "app",
    "cors_origins_from_env",
    "create_app",
]
