from __future__ import annotations

"""File-backed scheduler surface for the AI Factory simulation queue.

This module persists simulation queue state under ``_state/control_plane/ai_factory`` and
provides a minimal admission/closeout API for the first hybrid pilot.

Design goals:
- stdlib-only
- append-only event logs for jobs and leases
- small materialized JSON state for easy inspection
- no remote execution or daemon loop in v0
"""

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from hummbl_ai_factory.ai_factory_queue import (
    QueueDecision,
    SimulationJob,
    SimulationReceipt,
    WriteLease,
    admit_job,
    issue_write_lease,
    utc_now,
    validate_simulation_job_payload,
    validate_simulation_receipt_payload,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATE_DIR = REPO_ROOT / "_state" / "control_plane" / "ai_factory"
DEFAULT_JOB_EVENTS_PATH = DEFAULT_STATE_DIR / "job_events.jsonl"
DEFAULT_LEASE_EVENTS_PATH = DEFAULT_STATE_DIR / "lease_events.jsonl"
DEFAULT_RECEIPTS_PATH = DEFAULT_STATE_DIR / "receipts.jsonl"
DEFAULT_STATE_PATH = DEFAULT_STATE_DIR / "queue_state.json"

_PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}
_ACTIVE_JOB_STATES = {"queued", "admitted", "running"}
_TERMINAL_JOB_STATES = {"completed", "failed", "blocked", "timed_out", "cancelled"}


@dataclass(frozen=True)
class QueueJobRecord:
    job: dict[str, Any]
    status: str
    enqueued_at: str
    admitted_at: str | None = None
    started_at: str | None = None
    host: str | None = None
    attempt: int = 0
    reason: str | None = None
    receipt_path: str | None = None
    lease_id: str | None = None


def _ensure_state_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    _ensure_state_dir(path.parent)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")


def _load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return json.loads(json.dumps(default))
    return json.loads(path.read_text(encoding="utf-8"))


def _save_json(path: Path, payload: dict[str, Any]) -> None:
    _ensure_state_dir(path.parent)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _default_state() -> dict[str, Any]:
    return {
        "schema_version": "ai_factory.queue_state.v0",
        "jobs": {},
        "leases": {},
        "updated_at": None,
    }


def _job_sort_key(record: dict[str, Any]) -> tuple[int, str]:
    job = record["job"]
    return (_PRIORITY_ORDER.get(job["priority"], 99), record["enqueued_at"])


def _deserialize_job(data: dict[str, Any]) -> SimulationJob:
    return SimulationJob(
        job_id=data["job_id"],
        campaign_id=data["campaign_id"],
        lane=data["lane"],
        scenario_id=data["scenario_id"],
        priority=data["priority"],
        worker_pool=data["worker_pool"],
        requested_by=data["requested_by"],
        repo_scope=_dataclass_from_dict("RepoScope", data["repo_scope"]),
        inputs=_dataclass_from_dict("SimulationInputs", data["inputs"]),
        outputs=_dataclass_from_dict("SimulationOutputs", data["outputs"]),
        budget=_dataclass_from_dict("SimulationBudget", data["budget"]),
        retry_policy=_dataclass_from_dict("RetryPolicy", data["retry_policy"]),
        governance=_dataclass_from_dict("GovernanceScope", data["governance"]),
        observability=_dataclass_from_dict("ObservabilityConfig", data["observability"]),
        schema_version=data["schema_version"],
    )


def _dataclass_from_dict(type_name: str, payload: dict[str, Any]) -> Any:
    from hummbl_ai_factory import ai_factory_queue as contracts

    cls = getattr(contracts, type_name)
    return cls(**payload)


class AIFactoryScheduler:
    def __init__(
        self,
        state_dir: Path | None = None,
        state_path: Path | None = None,
        job_events_path: Path | None = None,
        lease_events_path: Path | None = None,
        receipts_path: Path | None = None,
    ) -> None:
        self.state_dir = state_dir or DEFAULT_STATE_DIR
        self.state_path = state_path or DEFAULT_STATE_PATH
        self.job_events_path = job_events_path or DEFAULT_JOB_EVENTS_PATH
        self.lease_events_path = lease_events_path or DEFAULT_LEASE_EVENTS_PATH
        self.receipts_path = receipts_path or DEFAULT_RECEIPTS_PATH
        _ensure_state_dir(self.state_dir)

    def load_state(self) -> dict[str, Any]:
        return _load_json(self.state_path, _default_state())

    def save_state(self, state: dict[str, Any]) -> None:
        state["updated_at"] = utc_now()
        _save_json(self.state_path, state)

    def enqueue_job(self, job: SimulationJob) -> None:
        payload = job.to_dict()
        validate_simulation_job_payload(payload)
        state = self.load_state()
        if job.job_id in state["jobs"]:
            raise ValueError(f"job already exists: {job.job_id}")
        record = QueueJobRecord(job=payload, status="queued", enqueued_at=utc_now())
        state["jobs"][job.job_id] = asdict(record)
        self.save_state(state)
        _append_jsonl(
            self.job_events_path,
            {
                "schema_version": "ai_factory.job_event.v0",
                "event_type": "job.enqueued",
                "timestamp": record.enqueued_at,
                "job_id": job.job_id,
                "payload": asdict(record),
            },
        )

    def active_leases(self) -> list[WriteLease]:
        state = self.load_state()
        leases: list[WriteLease] = []
        for raw in state["leases"].values():
            if raw["status"] != "active":
                continue
            leases.append(WriteLease(**raw))
        return leases

    def list_jobs(self, *, status: str | None = None) -> list[dict[str, Any]]:
        state = self.load_state()
        jobs = list(state["jobs"].values())
        if status is not None:
            jobs = [job for job in jobs if job["status"] == status]
        return sorted(jobs, key=_job_sort_key)

    def admit_next_job(self, worker_pool: str, owner: str, branch: str = "") -> dict[str, Any] | None:
        state = self.load_state()
        candidates = [
            record
            for record in state["jobs"].values()
            if record["status"] == "queued" and record["job"]["worker_pool"] == worker_pool
        ]
        for candidate in sorted(candidates, key=_job_sort_key):
            job = _deserialize_job(candidate["job"])
            decision: QueueDecision = admit_job(job, self.active_leases())
            if not decision.admitted:
                candidate["reason"] = decision.reason
                continue
            candidate["status"] = "admitted"
            candidate["admitted_at"] = utc_now()
            candidate["attempt"] = int(candidate.get("attempt", 0)) + 1
            candidate["reason"] = decision.reason
            if decision.requires_write_lease:
                lease = issue_write_lease(job, owner=owner, branch=branch, ttl_minutes=job.budget.ttl_minutes)
                candidate["lease_id"] = lease.lease_id
                state["leases"][lease.lease_id] = lease.to_dict()
                _append_jsonl(
                    self.lease_events_path,
                    {
                        "schema_version": "ai_factory.lease_event.v0",
                        "event_type": "lease.issued",
                        "timestamp": candidate["admitted_at"],
                        "lease_id": lease.lease_id,
                        "job_id": job.job_id,
                        "payload": lease.to_dict(),
                    },
                )
            self.save_state(state)
            _append_jsonl(
                self.job_events_path,
                {
                    "schema_version": "ai_factory.job_event.v0",
                    "event_type": "job.admitted",
                    "timestamp": candidate["admitted_at"],
                    "job_id": job.job_id,
                    "payload": {
                        "status": candidate["status"],
                        "attempt": candidate["attempt"],
                        "reason": candidate["reason"],
                        "lease_id": candidate.get("lease_id"),
                    },
                },
            )
            return candidate
        self.save_state(state)
        return None

    def start_job(self, job_id: str, host: str) -> dict[str, Any]:
        state = self.load_state()
        if job_id not in state["jobs"]:
            raise ValueError(f"unknown job: {job_id}")
        record = state["jobs"][job_id]
        if record["status"] != "admitted":
            raise ValueError(f"job must be admitted before start, got {record['status']!r}")
        record["status"] = "running"
        record["started_at"] = utc_now()
        record["host"] = host
        self.save_state(state)
        _append_jsonl(
            self.job_events_path,
            {
                "schema_version": "ai_factory.job_event.v0",
                "event_type": "job.started",
                "timestamp": record["started_at"],
                "job_id": job_id,
                "payload": {"host": host, "attempt": record["attempt"]},
            },
        )
        return record

    def complete_job(self, receipt: SimulationReceipt) -> dict[str, Any]:
        payload = receipt.to_dict()
        validate_simulation_receipt_payload(payload)
        state = self.load_state()
        if receipt.job_id not in state["jobs"]:
            raise ValueError(f"unknown job: {receipt.job_id}")
        record = state["jobs"][receipt.job_id]
        if record["status"] not in {"admitted", "running"}:
            raise ValueError(f"job cannot complete from state {record['status']!r}")
        if receipt.status not in _TERMINAL_JOB_STATES:
            raise ValueError(f"receipt status must be terminal, got {receipt.status!r}")
        record["status"] = receipt.status
        record["receipt_path"] = str(self.receipts_path)
        record["reason"] = receipt.failure_reason
        _append_jsonl(
            self.receipts_path,
            {
                "schema_version": "ai_factory.receipt_event.v0",
                "event_type": "receipt.recorded",
                "timestamp": utc_now(),
                "job_id": receipt.job_id,
                "payload": payload,
            },
        )
        _append_jsonl(
            self.job_events_path,
            {
                "schema_version": "ai_factory.job_event.v0",
                "event_type": "job.completed",
                "timestamp": utc_now(),
                "job_id": receipt.job_id,
                "payload": {"status": receipt.status, "cleanup_state": receipt.cleanup_state},
            },
        )
        lease_id = record.get("lease_id")
        if lease_id and lease_id in state["leases"]:
            lease = state["leases"][lease_id]
            lease["status"] = "released" if receipt.cleanup_state == "released" else "expired"
            lease["release_reason"] = receipt.cleanup_state
            _append_jsonl(
                self.lease_events_path,
                {
                    "schema_version": "ai_factory.lease_event.v0",
                    "event_type": "lease.released",
                    "timestamp": utc_now(),
                    "lease_id": lease_id,
                    "job_id": receipt.job_id,
                    "payload": lease,
                },
            )
        self.save_state(state)
        return record


def _load_job_from_file(path: Path) -> SimulationJob:
    payload = json.loads(path.read_text(encoding="utf-8"))
    validate_simulation_job_payload(payload)
    return _deserialize_job(payload)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AI Factory scheduler v0")
    sub = parser.add_subparsers(dest="command", required=True)

    enqueue_parser = sub.add_parser("enqueue", help="enqueue a simulation job JSON")
    enqueue_parser.add_argument("job_file")

    admit_parser = sub.add_parser("admit-next", help="admit the next queued job for a worker pool")
    admit_parser.add_argument("--pool", required=True)
    admit_parser.add_argument("--owner", required=True)
    admit_parser.add_argument("--branch", default="")

    start_parser = sub.add_parser("start", help="mark an admitted job as running")
    start_parser.add_argument("job_id")
    start_parser.add_argument("--host", required=True)

    complete_parser = sub.add_parser("complete", help="record a simulation receipt JSON")
    complete_parser.add_argument("receipt_file")

    list_parser = sub.add_parser("list", help="list jobs")
    list_parser.add_argument("--status", default=None)

    args = parser.parse_args(argv)
    scheduler = AIFactoryScheduler()

    if args.command == "enqueue":
        job = _load_job_from_file(Path(args.job_file))
        scheduler.enqueue_job(job)
        print(job.job_id)
        return 0
    if args.command == "admit-next":
        admitted = scheduler.admit_next_job(args.pool, owner=args.owner, branch=args.branch)
        print(json.dumps(admitted, indent=2, sort_keys=True))
        return 0
    if args.command == "start":
        record = scheduler.start_job(args.job_id, host=args.host)
        print(json.dumps(record, indent=2, sort_keys=True))
        return 0
    if args.command == "complete":
        payload = json.loads(Path(args.receipt_file).read_text(encoding="utf-8"))
        validate_simulation_receipt_payload(payload)
        receipt = SimulationReceipt(**payload)
        record = scheduler.complete_job(receipt)
        print(json.dumps(record, indent=2, sort_keys=True))
        return 0
    if args.command == "list":
        print(json.dumps(scheduler.list_jobs(status=args.status), indent=2, sort_keys=True))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
