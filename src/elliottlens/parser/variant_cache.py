"""Work shared between the equal-wick variants of one analysis (P36.4; R-PIV-2).

``analyze_pivots`` parses every choice of equal-wick pivots. Two variants differ only at their
tied pivots, so a span without a differing pivot has the same parse in both. ``VariantCache``
keeps each span's result under the pivots that can differ inside it and hands it to the later
variants.

The result must be identical to parsing every variant on its own, its statistics included
(attempted groupings, rejections per rule with the first message, partial counts). An entry
therefore keeps a log of what its computation recorded and which other entries it read, in
order. Using it in a later variant replays the log once per variant, as if it were computed.
Pure bookkeeping: no rule and no search order is decided here.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Callable, Hashable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId


@dataclass(slots=True)
class _Records:
    """Consecutive statistics of one log, per chain level."""

    attempted: dict[int, int] = field(default_factory=dict)
    rejections: dict[tuple[int, RuleId], tuple[int, str]] = field(default_factory=dict)


@dataclass(slots=True, eq=False)
class Entry:
    """One computed span: its value, its log and the last variant that counted it.

    ``publish`` is set for spans whose value the parser of ``level`` also lists in its memo
    (read by ``verified_substructures``).
    """

    level: int
    publish: Hashable | None = None
    value: Any = None
    log: list[_Records | Entry] = field(default_factory=list)
    variant: int = -1


class _LevelParser(Protocol):
    def absorb(
        self, attempted: int, rejections: Iterable[tuple[RuleId, int, str]]
    ) -> None: ...

    def publish(self, key: Hashable, value: Any) -> None: ...


@dataclass(frozen=True, slots=True)
class VaryingPivots:
    """The pivots of one scale that another variant may replace, in bar order."""

    bars: tuple[int, ...]
    marks: tuple[Hashable, ...]

    @classmethod
    def of(cls, pivots: Iterable[Pivot]) -> VaryingPivots:
        """Collect ``pivots`` (already in bar order)."""
        found = tuple(pivots)
        return cls(
            tuple(p.index for p in found), tuple((p.index, p.kind, p.tie_group) for p in found)
        )

    def between(self, start: int, end: int) -> tuple[Hashable, ...]:
        """Identity of the varying pivots on the bars ``start..end`` (both included)."""
        if not self.bars:
            return ()
        return self.marks[bisect_left(self.bars, start) : bisect_right(self.bars, end)]


class VariantCache:
    """Span results of one ``analyze_pivots`` call, for a parser chain over its variants."""

    def __init__(self, variants: Sequence[Sequence[Pivot]]) -> None:
        """Prepare for ``variants`` of one pivot sequence (same finer scales for all)."""
        sets = [frozenset(variant) for variant in variants]
        self._fixed = frozenset.intersection(*sets) if sets else frozenset()
        self._entries: dict[Hashable, Entry] = {}
        self._parsers: dict[int, _LevelParser] = {}
        self._logs: list[list[_Records | Entry]] = []
        self._seen: list[set[int]] = []  # ids of the entries already in each open log
        self._variant = -1

    def start_variant(self) -> None:
        """The chain's parsers are about to be reset for the next variant."""
        self._variant += 1
        self._parsers.clear()

    def register(self, level: int, parser: _LevelParser) -> None:
        """``parser`` handles chain level ``level`` (0 = the count scale) in this variant."""
        self._parsers[level] = parser

    def varying(self, variant: Sequence[Pivot]) -> VaryingPivots:
        """The pivots of ``variant`` that are not in every variant."""
        return VaryingPivots.of(p for p in variant if p not in self._fixed)

    def entry(
        self,
        key: Hashable,
        level: int,
        compute: Callable[[], Any],
        *,
        publish: Hashable | None = None,
    ) -> Entry:
        """The entry of ``key`` with its statistics counted in this variant."""
        found = self._entries.get(key)
        if found is None:
            found = self._run(Entry(level, publish), compute)
            self._entries[key] = found
        else:
            self._replay(found)
        return found

    def _run(self, entry: Entry, compute: Callable[[], Any]) -> Entry:
        """Compute ``entry`` now and log what it records and reads."""
        self._logs.append(entry.log)
        self._seen.append(set())
        try:
            entry.value = compute()
        finally:
            self._logs.pop()
            self._seen.pop()
        entry.variant = self._variant
        if entry.publish is not None:
            self._parsers[entry.level].publish(entry.publish, entry.value)
        return entry

    def read(self, entry: Entry) -> None:
        """The running computation used ``entry``.

        An entry counts once per variant, so only its first reading is logged, and one that
        records nothing is not logged at all.
        """
        if not self._logs or not (entry.log or (entry.value and entry.publish is not None)):
            return
        seen = self._seen[-1]
        if id(entry) not in seen:
            seen.add(id(entry))
            self._logs[-1].append(entry)

    def attempted(self, level: int, count: int) -> None:
        """Log ``count`` attempted groupings of the parser on ``level``."""
        if self._logs and count:
            records = self._open_records()
            records.attempted[level] = records.attempted.get(level, 0) + count

    def rejected(self, level: int, rule_id: RuleId, message: str) -> None:
        """Log one rejection of the parser on ``level``."""
        if self._logs:
            records = self._open_records()
            count, first = records.rejections.get((level, rule_id), (0, message))
            records.rejections[(level, rule_id)] = (count + 1, first)

    def _open_records(self) -> _Records:
        log = self._logs[-1]
        if not log or not isinstance(log[-1], _Records):
            log.append(_Records())
        last = log[-1]
        assert isinstance(last, _Records)
        return last

    def _replay(self, entry: Entry) -> None:
        variant = self._variant
        if entry.variant == variant:
            return
        entry.variant = variant
        for item in entry.log:
            if isinstance(item, Entry):
                if item.variant != variant:
                    self._replay(item)
                continue
            for level, count in item.attempted.items():
                self._parsers[level].absorb(count, ())
            for (level, rule_id), (count, message) in item.rejections.items():
                self._parsers[level].absorb(0, ((rule_id, count, message),))
        if entry.publish is not None:
            self._parsers[entry.level].publish(entry.publish, entry.value)


__all__ = ["Entry", "VariantCache", "VaryingPivots"]
