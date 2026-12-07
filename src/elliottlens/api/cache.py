"""Process-wide LRU cache of structural analyses for the live sessions (P20.4).

A structural analysis (parse, near misses, deepening; ``service.StructuralAnalysis``) depends
only on the pivot levels and the analysis options. Sessions of the same market (two charts,
a page reload) therefore share it. Key: symbol, interval, base scale N, options, the sha256 of
the candle content up to the last confirmed count pivot and the structural
``levels_signature`` itself — a pivot before the last one may still depend on later candles,
so the content digest alone would not be exact; with the signature a hit always equals the
full analysis.

The memory limit is in bytes (``ELLIOTTLENS_CACHE_MAX_MB``); an entry's size is estimated once
when stored (pickled size by default). Least recently used entries are evicted first; an
entry larger than the limit is not stored.
"""

from __future__ import annotations

import hashlib
import os
import pickle
import struct
import threading
from collections import OrderedDict
from collections.abc import Callable, Hashable, Sequence

from elliottlens.api.models import CandleIn

DEFAULT_CACHE_MAX_MB: int = 256
ENV_CACHE_MAX_MB = "ELLIOTTLENS_CACHE_MAX_MB"
BYTES_PER_MB: int = 1024 * 1024


def pickled_size(value: object) -> int:
    """Estimated memory of ``value``: its pickled size in bytes."""
    return len(pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL))


def content_digest(candles: Sequence[CandleIn], last_bar: int) -> str:
    """sha256 of the OHLCV content and timestamps of ``candles[0..last_bar]``."""
    digest = hashlib.sha256()
    for candle in candles[: last_bar + 1]:
        digest.update(struct.pack("<d", candle.timestamp.timestamp()))
        digest.update(
            struct.pack("<5d", candle.open, candle.high, candle.low, candle.close, candle.volume)
        )
    return digest.hexdigest()


class StructureCache[V]:
    """Thread-safe LRU cache bounded by an estimated byte size."""

    def __init__(
        self,
        max_bytes: int = DEFAULT_CACHE_MAX_MB * BYTES_PER_MB,
        *,
        size_of: Callable[[V], int] = pickled_size,
    ) -> None:
        self.max_bytes = max_bytes
        self._size_of = size_of
        self._entries: OrderedDict[Hashable, tuple[V, int]] = OrderedDict()
        self._lock = threading.Lock()
        self.bytes_used = 0
        self.hits = 0
        self.misses = 0

    @classmethod
    def from_env(cls) -> StructureCache[V]:
        """Cache with the limit from ``ELLIOTTLENS_CACHE_MAX_MB`` (default 256 MB)."""
        value = os.environ.get(ENV_CACHE_MAX_MB)
        megabytes = int(value) if value else DEFAULT_CACHE_MAX_MB
        return cls(megabytes * BYTES_PER_MB)

    def __len__(self) -> int:
        return len(self._entries)

    def get(self, key: Hashable) -> V | None:
        """The cached value (now most recently used) or ``None``."""
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self.misses += 1
                return None
            self._entries.move_to_end(key)
            self.hits += 1
            return entry[0]

    def put(self, key: Hashable, value: V) -> None:
        """Store ``value``, evicting least recently used entries beyond the byte limit."""
        size = self._size_of(value)
        if size > self.max_bytes:
            return
        with self._lock:
            old = self._entries.pop(key, None)
            if old is not None:
                self.bytes_used -= old[1]
            self._entries[key] = (value, size)
            self.bytes_used += size
            while self.bytes_used > self.max_bytes:
                _, (_, evicted) = self._entries.popitem(last=False)
                self.bytes_used -= evicted


__all__ = [
    "DEFAULT_CACHE_MAX_MB",
    "ENV_CACHE_MAX_MB",
    "StructureCache",
    "content_digest",
    "pickled_size",
]
