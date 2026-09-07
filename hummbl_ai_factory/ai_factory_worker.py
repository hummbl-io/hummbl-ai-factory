from __future__ import annotations

"""Worker loop for the AI Factory simulation scheduler."""

import argparse
import json
import os
import time
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

from hummbl_ai_factory.ai_factory_executors import (
    ExecutorContext,
    ExecutorRegistry,
    SimulationExecutor,
    build_default_executor_registry,
)
from hummbl_ai_factory.ai_factory_queue import (
    GovernanceScope,
    ObservabilityConfig,
    RepoScope,
    RetryPolicy,
    SimulationBudget,
    SimulationInputs,
    SimulationJob,
    SimulationOutputs,
    SimulationReceipt,
    utc_now,
)
from hummbl_ai_factory.ai_factory_scheduler import AIFactoryScheduler

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATE_DIR = REPO_ROOT / "_state" / "control_plane" / "ai_factory"
DEFAULT_HEARTBEAT_DIR = DEFAULT_STATE_DIR / "worker_heartbeats"


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _safe_name(value: str) -> str:
    return "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in value)


def _job_from_payload(payload: dict[str, Any]) -> SimulationJob:
    return SimulationJob(
        job_id=payload["job_id"],
        campaign_id=payload["campaign_id"],
        lane=payload["lane"],
        scenario_id=payload["scenario_id"],
        priority=payload["priority"],
        worker_pool=payload["worker_pool"],
        executor_hint=payload.get("executor_hint"),
        requested_by=payload["requested_by"],
        repo_scope=RepoScope(**payload["repo_scope"]),
        inputs=SimulationInputs(**payload["inputs"]),
        outputs=SimulationOutputs(**payload["outputs"]),
        budget=SimulationBudget(**payload["budget"]),
        retry_policy=RetryPolicy(**payload["retry_policy"]),
        governance=GovernanceScope(**payload["governance"]),
        observability=ObservabilityConfig(**payload["observability"]),
        schema_version=payload["schema_version"],
    )


@dataclass(frozen=True)
class WorkerLoopResult:
    action: str
    job_id: str | None
    status: str
    executor_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AIFactoryWorker:
    def __init__(
        self,
        *,
        scheduler: AIFactoryScheduler | None = None,
        worker_pool: str,
        owner: str,
        host: str,
        branch: str = "",
        poll_interval_seconds: float = 5.0,
        heartbeat_retention_seconds: float = 30.0,
        heartbeat_dir: Path | None = None,
        executor: Callable[[SimulationJob, str], SimulationReceipt] | SimulationExecutor | None = None,
        executor_registry: ExecutorRegistry | None = None,
        executor_name: str | None = None,
    ) -> None:
        self.scheduler = scheduler or AIFactoryScheduler()
        self.worker_pool = worker_pool
        self.owner = owner
        self.host = host
        self.branch = branch
        self.poll_interval_seconds = poll_interval_seconds
        self.heartbeat_retention_seconds = heartbeat_retention_seconds
        self.heartbeat_dir = heartbeat_dir or DEFAULT_HEARTBEAT_DIR
        self.executor_registry = executor_registry or build_default_executor_registry()
        self.executor_name = executor_name
        self.executor = executor
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._completed_count = 0
        self._failed_count = 0
        self._last_result: WorkerLoopResult | None = None

    def _resolve_executor(self, job: SimulationJob) -> tuple[str, Callable[[SimulationJob, str], SimulationReceipt]]:
        preferred = self.executor_name or job.executor_hint
        if self.executor is not None:
            if hasattr(self.executor, "run") and hasattr(self.executor, "name"):
                executor_obj = self.executor

                def _adapter(run_job: SimulationJob, host: str) -> SimulationReceipt:
                    return executor_obj.run(
                        run_job,
                        ExecutorContext(
                            host=host,
                            owner=self.owner,
                            worker_pool=self.worker_pool,
                            branch=self.branch,
                        ),
                    )

                return str(executor_obj.name), _adapter
            return "callable_executor", self.executor

        executor_obj = self.executor_registry.resolve(job, preferred=preferred)

        def _adapter(run_job: SimulationJob, host: str) -> SimulationReceipt:
            return executor_obj.run(
                run_job,
                ExecutorContext(
                    host=host,
                    owner=self.owner,
                    worker_pool=self.worker_pool,
                    branch=self.branch,
                ),
            )

        return executor_obj.name, _adapter

    @property
    def heartbeat_path(self) -> Path:
        filename = f"{_safe_name(self.owner)}_{_safe_name(self.worker_pool)}_{_safe_name(self.host)}.json"
        return self.heartbeat_dir / filename

    def _write_heartbeat(
        self,
        *,
        status: str,
        active_job_id: str | None = None,
        last_result: WorkerLoopResult | None = None,
        detail: str | None = None,
    ) -> None:
        _ensure_dir(self.heartbeat_dir)
        payload = {
            "schema_version": "ai_factory.worker_heartbeat.v0",
            "owner": self.owner,
            "worker_pool": self.worker_pool,
            "host": self.host,
            "pid": os.getpid(),
            "timestamp": utc_now(),
            "status": status,
            "active_job_id": active_job_id,
            "executor_name": self._last_result.executor_name if self._last_result else self.executor_name,
            "completed_count": self._completed_count,
            "failed_count": self._failed_count,
            "poll_interval_seconds": self.poll_interval_seconds,
            "last_result": (last_result or self._last_result).to_dict() if (last_result or self._last_result) else None,
            "detail": detail,
        }
        self.heartbeat_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def _prune_stale_peer_heartbeats(self) -> None:
        if self.heartbeat_retention_seconds <= 0:
            return
        _ensure_dir(self.heartbeat_dir)
        cutoff_ts = time.time() - self.heartbeat_retention_seconds
        for path in self.heartbeat_dir.glob("*.json"):
            if path == self.heartbeat_path:
                continue
            try:
                if path.stat().st_mtime < cutoff_ts:
                    path.unlink()
            except OSError:
                pass

    def run_once(self) -> WorkerLoopResult:
        self._prune_stale_peer_heartbeats()
        admitted = self.scheduler.admit_next_job(self.worker_pool, owner=self.owner, branch=self.branch)
        if admitted is None:
            result = WorkerLoopResult(action="idle", job_id=None, status="idle", executor_name=self.executor_name)
            self._last_result = result
            self._write_heartbeat(status="idle", last_result=result)
            return result

        job = _job_from_payload(admitted["job"])
        executor_name, executor = self._resolve_executor(job)
        self.scheduler.start_job(job.job_id, host=self.host)
        self._write_heartbeat(status="running", active_job_id=job.job_id)

        try:
            receipt = executor(job, self.host)
        except Exception as exc:
            self._failed_count += 1
            failed_receipt = SimulationReceipt(
                job_id=job.job_id,
                campaign_id=job.campaign_id,
                lane=job.lane,
                worker_pool=job.worker_pool,
                host=self.host,
                status="failed",
                started_at=utc_now(),
                completed_at=utc_now(),
                attempt=int(admitted.get("attempt", 1)),
                artifact_dir=job.outputs.artifact_dir,
                artifact_manifest=[],
                write_scope=job.repo_scope.write_scope,
                bus_receipt_posted=False,
                cleanup_state="released",
                failure_reason=str(exc),
            )
            self.scheduler.complete_job(failed_receipt)
            result = WorkerLoopResult(action="completed", job_id=job.job_id, status="failed", executor_name=executor_name)
            self._last_result = result
            self._write_heartbeat(status="error", active_job_id=job.job_id, last_result=result, detail=str(exc))
            return result

        normalized_receipt = SimulationReceipt(
            job_id=receipt.job_id,
            campaign_id=receipt.campaign_id,
            lane=receipt.lane,
            worker_pool=receipt.worker_pool,
            host=receipt.host or self.host,
            status=receipt.status,
            started_at=receipt.started_at,
            completed_at=receipt.completed_at,
            attempt=int(admitted.get("attempt", 1)),
            artifact_dir=receipt.artifact_dir,
            artifact_manifest=list(receipt.artifact_manifest),
            write_scope=receipt.write_scope,
            bus_receipt_posted=receipt.bus_receipt_posted,
            cleanup_state=receipt.cleanup_state,
            failure_reason=receipt.failure_reason,
            schema_version=receipt.schema_version,
        )
        self.scheduler.complete_job(normalized_receipt)
        if normalized_receipt.status == "completed":
            self._completed_count += 1
        else:
            self._failed_count += 1
        result = WorkerLoopResult(
            action="completed",
            job_id=job.job_id,
            status=normalized_receipt.status,
            executor_name=executor_name,
        )
        self._last_result = result
        self._write_heartbeat(status="idle", last_result=result)
        return result

    def run_forever(self, *, max_iterations: int | None = None) -> None:
        self._stop_event.clear()
        iterations = 0
        while not self._stop_event.is_set():
            self.run_once()
            iterations += 1
            if max_iterations is not None and iterations >= max_iterations:
                break
            self._stop_event.wait(self.poll_interval_seconds)
        self._write_heartbeat(status="stopped")

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self.run_forever, name=f"ai-factory-{self.worker_pool}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            self._thread = None
        self._write_heartbeat(status="stopped")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AI Factory worker loop v0")
    parser.add_argument("--pool", required=True)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--host", required=True)
    parser.add_argument("--branch", default="")
    parser.add_argument("--executor", default=None)
    parser.add_argument("--poll-interval", type=float, default=5.0)
    parser.add_argument("--max-iterations", type=int, default=1)
    args = parser.parse_args(argv)

    worker = AIFactoryWorker(
        worker_pool=args.pool,
        owner=args.owner,
        host=args.host,
        branch=args.branch,
        executor_name=args.executor,
        poll_interval_seconds=args.poll_interval,
    )
    worker.run_forever(max_iterations=args.max_iterations)
    print(json.dumps(json.loads(worker.heartbeat_path.read_text(encoding="utf-8")), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
