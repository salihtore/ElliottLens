"""FastAPI application factory and HTTP endpoints for ElliottLens."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, status

from elliottlens.api.models import AnalyzeRequest, AnalyzeResponse, HealthResponse
from elliottlens.api.service import run_analysis
from elliottlens.data.validation import OHLCVValidationError


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title="ElliottLens API",
        version="0.0.1",
        description="Rule-based Elliott Wave analysis service",
    )

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @application.post("/analyze", response_model=AnalyzeResponse)
    def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
        try:
            return run_analysis(request)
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

    return application


app = create_app()

__all__ = ["app", "create_app"]
