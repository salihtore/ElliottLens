"""Tests for P6.3 React + Lightweight Charts web app and CORS support."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from elliottlens.api import create_app

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"


def test_api_allows_cors_preflight_for_web_client() -> None:
    """FastAPI responds with CORS headers so the React client can call POST /analyze."""
    client = TestClient(create_app())
    resp = client.options(
        "/analyze",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert resp.status_code == 200
    assert "access-control-allow-origin" in resp.headers


def test_web_package_declares_react_and_lightweight_charts() -> None:
    """web/package.json must declare react, react-dom, and lightweight-charts."""
    pkg_path = WEB_DIR / "package.json"
    assert pkg_path.is_file(), f"Missing {pkg_path}"
    pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    deps = pkg.get("dependencies", {})
    assert "react" in deps
    assert "react-dom" in deps
    assert "lightweight-charts" in deps


def test_web_source_files_and_degree_colors_exist() -> None:
    """Core chart component, wave overlay mapper, and app entrypoint must exist."""
    for rel in (
        "index.html",
        "tsconfig.json",
        "vite.config.ts",
        "src/main.tsx",
        "src/App.tsx",
        "src/types.ts",
        "src/waveOverlay.ts",
        "src/countSelection.ts",
        "src/reviewReasons.ts",
        "src/components/ElliottChart.tsx",
        "src/waveOverlay.test.ts",
    ):
        assert (WEB_DIR / rel).is_file(), f"Missing web file: {rel}"

    vite_config = (WEB_DIR / "vite.config.ts").read_text(encoding="utf-8")
    assert '"/analysis-jobs": "http://127.0.0.1:8000"' in vite_config
    app_source = (WEB_DIR / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "useState(15)" in app_source
    assert "görünürlüğü" in app_source
    assert "Dalga etiketlerini göster" in app_source
    assert "CSV dosyası yükleyerek başla" in app_source
    assert "pivot`" in app_source
    assert "Neden sayım bulunamadı?" in app_source
    assert "rejected_by_rule" in app_source
    assert "RULE_SUMMARIES_TR" in app_source
    assert "Teknik ayrıntı" in app_source
    assert "Analiz Aralığı" in app_source
    assert 'value="recent"' in app_source
    assert 'value="full"' in app_source

    if (WEB_DIR / "node_modules").is_dir():
        proc = subprocess.run(
            ["node", "--test"],
            cwd=WEB_DIR,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"web unit tests failed:\n{proc.stdout}\n{proc.stderr}"


def test_professional_interface_uses_shortcuts_instead_of_workflow_copy() -> None:
    app_source = (WEB_DIR / "src" / "App.tsx").read_text(encoding="utf-8")

    assert "Sayım nasıl etiketlenir?" not in app_source
    assert "CSV dosyası yükleyerek başla" in app_source
    assert "Klavye kısayolları" in app_source
    assert 'event.key === "ArrowLeft"' in app_source
    assert "helpOpen" in app_source
    assert "Onayla" in app_source
    assert "Reddet" in app_source
    assert "Düzelt" in app_source
