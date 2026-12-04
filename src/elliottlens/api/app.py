"""FastAPI application factory and HTTP endpoints for ElliottLens."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from elliottlens.api.models import AnalyzeRequest, AnalyzeResponse, HealthResponse
from elliottlens.api.service import run_analysis
from elliottlens.api.store import CountStore, InMemoryCountStore, JsonFileCountStore
from elliottlens.data.validation import OHLCVValidationError


def _default_store() -> CountStore:
    counts_dir = os.environ.get("ELLIOTTLENS_COUNTS_DIR")
    if counts_dir:
        return JsonFileCountStore(Path(counts_dir))
    return InMemoryCountStore()


def create_app(*, store: CountStore | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    active_store = store if store is not None else _default_store()

    application = FastAPI(
        title="ElliottLens API",
        version="0.0.1",
        description="Rule-based Elliott Wave analysis service",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @application.post("/analyze", response_model=AnalyzeResponse)
    def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
        try:
            result = run_analysis(request)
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
        return result

    @application.get("/counts/{count_id}", response_model=AnalyzeResponse)
    def get_count(count_id: str) -> AnalyzeResponse:
        saved = active_store.get(count_id)
        if saved is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Count {count_id!r} not found",
            )
        return saved

    return application


app = create_app()

__all__ = ["app", "create_app"]
