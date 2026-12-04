"""Count persistence backends for the FastAPI layer (P6.2)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Protocol

from elliottlens.api.models import AnalyzeResponse

SAFE_COUNT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class CountStore(Protocol):
    """Storage interface for saving and retrieving analyzed Elliott Wave counts."""

    def save(self, response: AnalyzeResponse) -> None:
        """Persist an ``AnalyzeResponse`` keyed by ``response.count_id``."""
        ...

    def get(self, count_id: str) -> AnalyzeResponse | None:
        """Retrieve a saved ``AnalyzeResponse`` by ID, or ``None`` if absent."""
        ...


class InMemoryCountStore:
    """In-memory count store suitable for stateless/test runs."""

    def __init__(self) -> None:
        self._items: dict[str, AnalyzeResponse] = {}

    def save(self, response: AnalyzeResponse) -> None:
        self._items[response.count_id] = response

    def get(self, count_id: str) -> AnalyzeResponse | None:
        return self._items.get(count_id)


class JsonFileCountStore:
    """JSON-file backed count store persisting counts across server restarts."""

    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path_for(self, count_id: str) -> Path:
        if not SAFE_COUNT_ID_RE.match(count_id):
            raise ValueError(f"Invalid count_id format: {count_id!r}")
        return self.directory / f"{count_id}.json"

    def save(self, response: AnalyzeResponse) -> None:
        target = self._path_for(response.count_id)
        target.write_text(response.model_dump_json(indent=2), encoding="utf-8")

    def get(self, count_id: str) -> AnalyzeResponse | None:
        if not SAFE_COUNT_ID_RE.match(count_id):
            return None
        target = self._path_for(count_id)
        if not target.is_file():
            return None
        return AnalyzeResponse.model_validate_json(target.read_text(encoding="utf-8"))


__all__ = ["CountStore", "InMemoryCountStore", "JsonFileCountStore"]
