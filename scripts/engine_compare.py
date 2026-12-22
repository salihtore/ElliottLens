"""P43: run the same requests on two checkouts of the engine and compare every field.

A speed-up must not change any result. ``run`` stores the complete answer of every request of a
folder, computed with the engine of the checkout ``--src`` names; ``compare`` lists every request
whose answers differ; ``measure`` gives time and peak memory of one request in a new process.

    python scripts/engine_compare.py run REQUESTS OUT --src OTHER/src [--workers 2]
    python scripts/engine_compare.py compare REQUESTS OUT_A OUT_B
    python scripts/engine_compare.py measure REQUEST.json --src OTHER/src

A request file holds ``{"kind": ..., "request": ...}``: ``analyze`` (``run_analysis``), ``job``
(``POST /analysis-jobs``) or ``session`` (``POST /sessions`` with ``request``, then one append and
one analysis per entry of ``batches``).
"""

from __future__ import annotations

import argparse
import ctypes
import json
import sys
import tempfile
import time
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

POLL_SECONDS = 0.05
BYTES_PER_MB = 1024 * 1024


def use_engine(src: str) -> None:
    """Import ``elliottlens`` from ``src`` in this process."""
    sys.path.insert(0, str(Path(src).resolve()))
    import elliottlens

    found = Path(elliottlens.__file__ or "").resolve()
    if Path(src).resolve() not in found.parents:
        raise RuntimeError(f"elliottlens comes from {found}, not from {src}")


def _analyze(request: dict[str, Any]) -> dict[str, Any]:
    """The response and everything behind it that the response shortens or leaves out."""
    from elliottlens.api import selection, service
    from elliottlens.api.models import AnalyzeRequest

    outcomes: list[Any] = []
    structures: list[Any] = []
    analyze, assemble = service.analyze_pivots, service.assemble_analysis

    def keep_outcome(*args: Any, **kwargs: Any) -> Any:
        found = analyze(*args, **kwargs)
        # The fallback search (R-DEC-8, P48) runs without wicks and is no count scale of the
        # answer; what it finds is in the response. Engines before P47 pass no ``wicks``.
        if "wicks" not in kwargs or kwargs["wicks"] is not None:
            outcomes.append(found)
        return found

    def keep_structure(req: Any, series: Any, levels: Any, structure: Any, **more: Any) -> Any:
        ranked = service.rank_parsed(
            series, levels, structure.outcome, mode=structure.mode, top_k=None
        )
        structures.append((ranked, structure.near_misses, structure.unverified))
        return assemble(req, series, levels, structure, **more)

    service.analyze_pivots = keep_outcome  # type: ignore[assignment]
    service.assemble_analysis = keep_structure
    try:
        response = service.run_analysis(AnalyzeRequest.model_validate(request))
    except selection.SelectionError as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}
    finally:
        service.analyze_pivots, service.assemble_analysis = analyze, assemble
    return {
        "response": response.model_dump_json(),
        # Per count scale: every count (tree, order), the statistics and the partial counts.
        "scales": [
            [repr(o.counts), o.attempted_groupings, repr(o.rejected_by_rule),
             repr(o.partial_counts), o.variants_truncated]
            for o in outcomes
        ],
        # All ranked counts with score and rank, near misses, all unverified candidates.
        "ranked": [repr(part) for part in structures],
    }


def _job(client: Any, request: dict[str, Any]) -> dict[str, Any]:
    job_id = client.post("/analysis-jobs", json=request).json()["job_id"]
    while True:
        job = client.get(f"/analysis-jobs/{job_id}").json()
        if job["status"] != "running":
            job.pop("job_id")
            return job
        time.sleep(POLL_SECONDS)


def _session(client: Any, request: dict[str, Any], batches: Sequence[Any]) -> dict[str, Any]:
    created = client.post("/sessions", json=request)
    sid = created.json()["session_id"]
    found = [client.get(f"/sessions/{sid}/analysis").json()]
    for batch in batches:
        appended = client.post(f"/sessions/{sid}/candles", json=batch)
        found.append([appended.status_code, client.get(f"/sessions/{sid}/analysis").json()])
    return {"analyses": found}


def answer(path: str) -> dict[str, Any]:
    """The complete answer of one request file."""
    case = json.loads(Path(path).read_text(encoding="utf-8"))
    kind = case.get("kind", "analyze")
    if kind == "analyze":
        return _analyze(case["request"])
    from fastapi.testclient import TestClient

    from elliottlens.api import create_app
    from elliottlens.api.store import InMemoryCountStore
    from elliottlens.labeling.database import SQLiteLabelStore

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = SQLiteLabelStore(Path(folder) / "labels.sqlite3")
        client = TestClient(create_app(store=InMemoryCountStore(), review_store=store))
        if kind == "job":
            return _job(client, case["request"])
        return _session(client, case["request"], case["batches"])


def _timed(path: str) -> tuple[str, dict[str, Any], float]:
    begin = time.perf_counter()
    return Path(path).name, answer(path), time.perf_counter() - begin


def run(requests: Path, out: Path, src: str, workers: int) -> None:
    """Answer every request file that has no answer in ``out`` yet."""
    out.mkdir(parents=True, exist_ok=True)
    todo = [str(p) for p in sorted(requests.glob("*.json")) if not (out / p.name).exists()]
    with ProcessPoolExecutor(workers, initializer=use_engine, initargs=(src,)) as pool:
        for job in as_completed([pool.submit(_timed, path) for path in todo]):
            name, found, seconds = job.result()
            (out / name).write_text(json.dumps(found), encoding="utf-8")
            print(f"{seconds:7.1f}s {name}", flush=True)


def compare(requests: Path, a: Path, b: Path) -> list[str]:
    """``name: field`` of every difference; a request without both answers is one too."""
    names = sorted(p.name for p in requests.glob("*.json"))
    bad = []
    for name in names:
        if not ((a / name).exists() and (b / name).exists()):
            bad.append(f"{name}: missing")
            continue
        x, y = (json.loads((d / name).read_text(encoding="utf-8")) for d in (a, b))
        bad += [f"{name}: {k}" for k in sorted({*x, *y}) if x.get(k) != y.get(k)]
    print(f"{len(names)} requests, {len(names) - len({r.split(':')[0] for r in bad})} identical")
    return bad


def peak_memory_mb() -> dict[str, int] | None:
    """Peak memory of this process: what it had in RAM and what it had allocated (Windows)."""
    if sys.platform != "win32":
        return None

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
            *((name, ctypes.c_size_t) for name in (
                "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
                "PagefileUsage", "PeakPagefileUsage")),
        ]

    counters = Counters(cb=ctypes.sizeof(Counters))
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    read = kernel.K32GetProcessMemoryInfo
    read.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    if not read(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError()
    return {
        "ram_mb": counters.PeakWorkingSetSize // BYTES_PER_MB,
        "allocated_mb": counters.PeakPagefileUsage // BYTES_PER_MB,
    }


def measure(path: Path) -> dict[str, Any]:
    """Seconds and peak memory of one ``run_analysis`` (call it in a process of its own)."""
    from elliottlens.api.models import AnalyzeRequest
    from elliottlens.api.service import run_analysis

    request = AnalyzeRequest.model_validate(
        json.loads(path.read_text(encoding="utf-8"))["request"]
    )
    before = peak_memory_mb()
    begin = time.perf_counter()
    response = run_analysis(request)
    seconds = time.perf_counter() - begin
    return {
        "request": path.stem, "seconds": round(seconds, 1), "before": before,
        "peak": peak_memory_mb(), "variants_truncated": response.variants_truncated,
        "counts": response.total_valid_counts,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Command line; ``compare`` exits with 1 when anything differs."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, paths in (("run", ("requests", "out")), ("compare", ("requests", "a", "b")),
                        ("measure", ("request",))):
        command = sub.add_parser(name)
        for path in paths:
            command.add_argument(path, type=Path)
        if name != "compare":
            command.add_argument("--src", default=str(ROOT / "src"))
        if name == "run":
            command.add_argument("--workers", type=int, default=2)
    args = parser.parse_args(argv)
    if args.command == "run":
        answers = (args.out / p.name for p in sorted(args.requests.glob("*.json")))
        if any(refuse_if_frozen(path, "engine_compare") for path in (args.out, *answers)):
            return 1
        run(args.requests, args.out, args.src, args.workers)
    elif args.command == "measure":
        use_engine(args.src)
        print(json.dumps(measure(args.request)), flush=True)
    else:
        bad = compare(args.requests, args.a, args.b)
        print("\n".join(bad))
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
