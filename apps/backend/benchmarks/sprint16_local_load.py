from __future__ import annotations

import concurrent.futures
import json
import sys
import tempfile
import threading
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kardo_backend.database import migrate
from kardo_backend.memory import MemoryService
from kardo_backend.security import AuthorizationService, ActorKind, Principal
from kardo_backend.tasks import TaskService


OPERATIONS = 100
WORKERS = 4
P95_BUDGET_MS = 1000.0
TOTAL_BUDGET_SECONDS = 60.0
TRACED_PEAK_BUDGET_BYTES = 64 * 1024 * 1024


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="kardo-s16-load-") as temporary:
        database = Path(temporary) / "load.sqlite3"
        migrate(database)
        authorization = AuthorizationService(database)
        tasks = TaskService(database, authorization)
        memory = MemoryService(database)
        desktop = Principal(ActorKind.DESKTOP, frozenset({"project:sprint16-load"}))
        latencies_ms: list[float] = []
        lock = threading.Lock()

        def operation(index: int) -> None:
            started = time.perf_counter()
            task, created = tasks.create(
                desktop,
                resource="project:sprint16-load",
                idempotency_key=f"load-{index}",
                request={"title": f"Load task {index}", "prompt": "synthetic local workload"},
            )
            if not created or not task.get("task_id"):
                raise RuntimeError("task_create_invariant_failed")
            memory.save(
                scope_type="project",
                scope_id="sprint16-load",
                content=f"Synthetic local memory item {index} for SQLite load measurement.",
                provenance="benchmark",
                consent=True,
            )
            results = memory.search(
                "synthetic local SQLite load", scope_type="project", scope_id="sprint16-load"
            )
            if not results:
                raise RuntimeError("memory_search_invariant_failed")
            elapsed_ms = (time.perf_counter() - started) * 1000
            with lock:
                latencies_ms.append(elapsed_ms)

        tracemalloc.start()
        started = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as executor:
            list(executor.map(operation, range(OPERATIONS)))
        duration_seconds = time.perf_counter() - started
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        ordered = sorted(latencies_ms)
        p95_ms = ordered[max(0, int(len(ordered) * 0.95) - 1)]
        passed = (
            len(latencies_ms) == OPERATIONS
            and p95_ms <= P95_BUDGET_MS
            and duration_seconds <= TOTAL_BUDGET_SECONDS
            and peak_bytes <= TRACED_PEAK_BUDGET_BYTES
        )
        print(json.dumps({
            "workload": "100 task creates + 100 memory saves/searches, temporary SQLite WAL",
            "workers": WORKERS,
            "operations": len(latencies_ms),
            "p95_operation_ms": round(p95_ms, 3),
            "total_seconds": round(duration_seconds, 3),
            "python_tracemalloc_peak_bytes": peak_bytes,
            "budgets": {
                "p95_operation_ms_max": P95_BUDGET_MS,
                "total_seconds_max": TOTAL_BUDGET_SECONDS,
                "python_tracemalloc_peak_bytes_max": TRACED_PEAK_BUDGET_BYTES,
            },
            "passed": passed,
        }, indent=2))
        if not passed:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
