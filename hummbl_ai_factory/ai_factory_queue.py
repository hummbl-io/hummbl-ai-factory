from __future__ import annotations

"""Stdlib-only contract helpers for the AI Factory simulation queue."""

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA_ROOT = Path(__file__).parent.parent / "schemas" / "ai_factory"
SIMULATION_JOB_SCHEMA_PATH = SCHEMA_ROOT / "simulation_job.schema.json"
SIMULATION_RECEIPT_SCHEMA_PATH = SCHEMA_ROOT / "simulation_receipt.schema.json"
WRITE_LEASE_SCHEMA_PATH = SCHEMA_ROOT / "write_lease.schema.json"

_JOB_ID_RE = re.compile(r"^sim_[a-z0-9][a-z0-9_-]{7,63}$")
_CAMPAIGN_ID_RE = re.compile(r"^camp_[a-z0-9][a-z0-9_-]{3,63}$")
_LANE_RE = re.compile(r"^simulations/[a-z0-9._-]+/[a-z0-9._-]+$")
_TIMESTAMP_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
_LEASE_ID_RE = re.compile(r"^lease_[a-z0-9][a-z0-9_-]{7,63}$")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class RepoScope:
    repo: str
    worktree: str | None
    write_scope: str


@dataclass(frozen=True)
class SimulationInputs:
    prompt_pack: str
    scenario_packet: str
    model_route: str
    artifacts_in: list[str]


@dataclass(frozen=True)
class SimulationOutputs:
    artifact_dir: str
    required_receipts: list[str]


@dataclass(frozen=True)
class SimulationBudget:
    ttl_minutes: int
    max_tokens: int
    max_usd: float


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int
    retryable_failures: list[str]


@dataclass(frozen=True)
class GovernanceScope:
    owner: str
    escalation_target: str
    requires_human_gate: bool


@dataclass(frozen=True)
class ObservabilityConfig:
    heartbeat_seconds: int
    progress_receipt_interval_seconds: int


@dataclass(frozen=True)
class SimulationJob:
    job_id: str
    campaign_id: str
    lane: str
    scenario_id: str
    priority: str
    worker_pool: str
    requested_by: str
    repo_scope: RepoScope
    inputs: SimulationInputs
    outputs: SimulationOutputs
    budget: SimulationBudget
    retry_policy: RetryPolicy
    governance: GovernanceScope
    observability: ObservabilityConfig
    executor_hint: str | None = None
    schema_version: str = "ai_factory.simulation_job.v0"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SimulationReceipt:
    job_id: str
    campaign_id: str
    lane: str
    worker_pool: str
    host: str
    status: str
    started_at: str
    completed_at: str
    attempt: int
    artifact_dir: str
    artifact_manifest: list[str]
    write_scope: str
    bus_receipt_posted: bool
    cleanup_state: str
    failure_reason: str | None = None
    schema_version: str = "ai_factory.simulation_receipt.v0"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class WriteLease:
    lease_id: str
    repo: str
    branch: str
    worktree: str
    job_id: str
    owner: str
    granted_at: str
    expires_at: str
    status: str
    release_reason: str | None = None
    schema_version: str = "ai_factory.write_lease.v0"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QueueDecision:
    admitted: bool
    reason: str
    requires_write_lease: bool


def _load_schema(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _require_keys(data: dict[str, Any], required: list[str], context: str) -> None:
    missing = [key for key in required if key not in data]
    if missing:
        raise ValueError(f"{context} missing required keys: {', '.join(missing)}")


def _require_enum(value: str, allowed: set[str], field: str) -> None:
    if value not in allowed:
        raise ValueError(f"{field} must be one of {sorted(allowed)}, got {value!r}")


def _require_allowed_keys(data: dict[str, Any], allowed: set[str], context: str) -> None:
    extra = sorted(set(data) - allowed)
    if extra:
        raise ValueError(f"{context} has unexpected keys: {', '.join(extra)}")


def _require_string(value: Any, field: str, *, min_length: int = 1) -> None:
    if not isinstance(value, str) or len(value) < min_length:
        raise ValueError(f"{field} must be a string with min_length={min_length}, got {value!r}")


def _require_bool(value: Any, field: str) -> None:
    if not isinstance(value, bool):
        raise ValueError(f"{field} must be a boolean, got {value!r}")


def _require_pattern(value: Any, pattern: re.Pattern[str], field: str) -> None:
    _require_string(value, field)
    if not pattern.fullmatch(value):
        raise ValueError(f"{field} does not match required pattern, got {value!r}")


def _require_positive_int(value: Any, field: str) -> None:
    if not isinstance(value, int) or value < 1:
        raise ValueError(f"{field} must be a positive integer, got {value!r}")


def _require_non_negative_number(value: Any, field: str) -> None:
    if not isinstance(value, (int, float)) or value < 0:
        raise ValueError(f"{field} must be a non-negative number, got {value!r}")


def _require_list(value: Any, field: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list, got {value!r}")
    return value


def _require_string_list(value: Any, field: str, *, min_items: int = 0, unique: bool = False) -> list[str]:
    items = _require_list(value, field)
    if len(items) < min_items:
        raise ValueError(f"{field} must contain at least {min_items} items")
    for index, item in enumerate(items):
        _require_string(item, f"{field}[{index}]")
    if unique and len(set(items)) != len(items):
        raise ValueError(f"{field} must not contain duplicate values")
    return items


def _require_nullable_string(value: Any, field: str) -> None:
    if value is not None:
        _require_string(value, field)


def validate_simulation_job_payload(data: dict[str, Any]) -> None:
    _require_allowed_keys(
        data,
        {
            "schema_version",
            "job_id",
            "campaign_id",
            "lane",
            "scenario_id",
            "priority",
            "worker_pool",
            "executor_hint",
            "requested_by",
            "repo_scope",
            "inputs",
            "outputs",
            "budget",
            "retry_policy",
            "governance",
            "observability",
        },
        "simulation job",
    )
    _require_keys(
        data,
        [
            "schema_version",
            "job_id",
            "campaign_id",
            "lane",
            "scenario_id",
            "priority",
            "worker_pool",
            "requested_by",
            "repo_scope",
            "inputs",
            "outputs",
            "budget",
            "retry_policy",
            "governance",
            "observability",
        ],
        "simulation job",
    )
    if data["schema_version"] != "ai_factory.simulation_job.v0":
        raise ValueError(f"unsupported simulation job schema version: {data['schema_version']!r}")
    _require_pattern(data["job_id"], _JOB_ID_RE, "job_id")
    _require_pattern(data["campaign_id"], _CAMPAIGN_ID_RE, "campaign_id")
    _require_pattern(data["lane"], _LANE_RE, "lane")
    _require_string(data["scenario_id"], "scenario_id")
    _require_enum(data["priority"], {"low", "normal", "high"}, "priority")
    _require_enum(data["worker_pool"], {"steady_read", "writer_guarded", "gpu_admitted", "surge_burst"}, "worker_pool")
    executor_hint = data.get("executor_hint")
    if executor_hint is not None:
        _require_string(executor_hint, "executor_hint")
    _require_string(data["requested_by"], "requested_by")
    repo_scope = data["repo_scope"]
    _require_allowed_keys(repo_scope, {"repo", "worktree", "write_scope"}, "repo_scope")
    _require_keys(repo_scope, ["repo", "worktree", "write_scope"], "repo_scope")
    _require_string(repo_scope["repo"], "repo_scope.repo")
    if repo_scope["worktree"] is not None:
        _require_string(repo_scope["worktree"], "repo_scope.worktree")
    _require_enum(repo_scope["write_scope"], {"read_only", "artifact_only", "scoped_write"}, "write_scope")
    inputs = data["inputs"]
    _require_allowed_keys(inputs, {"prompt_pack", "scenario_packet", "model_route", "artifacts_in"}, "inputs")
    _require_keys(inputs, ["prompt_pack", "scenario_packet", "model_route", "artifacts_in"], "inputs")
    _require_string(inputs["prompt_pack"], "inputs.prompt_pack")
    _require_string(inputs["scenario_packet"], "inputs.scenario_packet")
    _require_string(inputs["model_route"], "inputs.model_route")
    _require_string_list(inputs["artifacts_in"], "inputs.artifacts_in")
    outputs = data["outputs"]
    _require_allowed_keys(outputs, {"artifact_dir", "required_receipts"}, "outputs")
    _require_keys(outputs, ["artifact_dir", "required_receipts"], "outputs")
    _require_string(outputs["artifact_dir"], "outputs.artifact_dir")
    required_receipts = _require_string_list(outputs["required_receipts"], "outputs.required_receipts", min_items=1, unique=True)
    for receipt in required_receipts:
        _require_enum(
            receipt,
            {"completion_receipt", "closeout_bus_receipt", "artifact_manifest", "write_lease_release"},
            "outputs.required_receipts[]",
        )
    budget = data["budget"]
    _require_allowed_keys(budget, {"ttl_minutes", "max_tokens", "max_usd"}, "budget")
    _require_keys(budget, ["ttl_minutes", "max_tokens", "max_usd"], "budget")
    _require_positive_int(budget["ttl_minutes"], "budget.ttl_minutes")
    _require_positive_int(budget["max_tokens"], "budget.max_tokens")
    _require_non_negative_number(budget["max_usd"], "budget.max_usd")
    retry_policy = data["retry_policy"]
    _require_allowed_keys(retry_policy, {"max_attempts", "retryable_failures"}, "retry_policy")
    _require_keys(retry_policy, ["max_attempts", "retryable_failures"], "retry_policy")
    _require_positive_int(retry_policy["max_attempts"], "retry_policy.max_attempts")
    retryable_failures = _require_string_list(
        retry_policy["retryable_failures"],
        "retry_policy.retryable_failures",
        unique=True,
    )
    for failure in retryable_failures:
        _require_enum(
            failure,
            {"transient_tool_error", "transient_network_error", "timeout", "worker_preempted", "host_yellow_freeze"},
            "retry_policy.retryable_failures[]",
        )
    governance = data["governance"]
    _require_allowed_keys(governance, {"owner", "escalation_target", "requires_human_gate"}, "governance")
    _require_keys(governance, ["owner", "escalation_target", "requires_human_gate"], "governance")
    _require_string(governance["owner"], "governance.owner")
    _require_string(governance["escalation_target"], "governance.escalation_target")
    _require_bool(governance["requires_human_gate"], "governance.requires_human_gate")
    observability = data["observability"]
    _require_allowed_keys(observability, {"heartbeat_seconds", "progress_receipt_interval_seconds"}, "observability")
    _require_keys(observability, ["heartbeat_seconds", "progress_receipt_interval_seconds"], "observability")
    _require_positive_int(observability["heartbeat_seconds"], "observability.heartbeat_seconds")
    _require_positive_int(observability["progress_receipt_interval_seconds"], "observability.progress_receipt_interval_seconds")
    if data["worker_pool"] == "writer_guarded" and repo_scope["write_scope"] != "scoped_write":
        raise ValueError("writer_guarded jobs must use repo_scope.write_scope='scoped_write'")
    if data["worker_pool"] in {"steady_read", "surge_burst"} and repo_scope["write_scope"] == "scoped_write":
        raise ValueError(f"{data['worker_pool']} jobs cannot request scoped_write")


def validate_simulation_receipt_payload(data: dict[str, Any]) -> None:
    _require_allowed_keys(
        data,
        {
            "schema_version",
            "job_id",
            "campaign_id",
            "lane",
            "worker_pool",
            "host",
            "status",
            "started_at",
            "completed_at",
            "attempt",
            "artifact_dir",
            "artifact_manifest",
            "write_scope",
            "bus_receipt_posted",
            "cleanup_state",
            "failure_reason",
        },
        "simulation receipt",
    )
    _require_keys(
        data,
        [
            "schema_version",
            "job_id",
            "campaign_id",
            "lane",
            "worker_pool",
            "host",
            "status",
            "started_at",
            "completed_at",
            "attempt",
            "artifact_dir",
            "artifact_manifest",
            "write_scope",
            "bus_receipt_posted",
            "cleanup_state",
        ],
        "simulation receipt",
    )
    if data["schema_version"] != "ai_factory.simulation_receipt.v0":
        raise ValueError(f"unsupported simulation receipt schema version: {data['schema_version']!r}")
    _require_pattern(data["job_id"], _JOB_ID_RE, "job_id")
    _require_pattern(data["campaign_id"], _CAMPAIGN_ID_RE, "campaign_id")
    _require_pattern(data["lane"], _LANE_RE, "lane")
    _require_enum(data["worker_pool"], {"steady_read", "writer_guarded", "gpu_admitted", "surge_burst"}, "worker_pool")
    _require_string(data["host"], "host")
    _require_enum(data["status"], {"completed", "failed", "blocked", "timed_out", "cancelled"}, "status")
    _require_pattern(data["started_at"], _TIMESTAMP_RE, "started_at")
    _require_pattern(data["completed_at"], _TIMESTAMP_RE, "completed_at")
    _require_positive_int(data["attempt"], "attempt")
    _require_string(data["artifact_dir"], "artifact_dir")
    _require_string_list(data["artifact_manifest"], "artifact_manifest")
    _require_enum(data["write_scope"], {"read_only", "artifact_only", "scoped_write"}, "write_scope")
    _require_bool(data["bus_receipt_posted"], "bus_receipt_posted")
    _require_enum(data["cleanup_state"], {"released", "stale", "cleanup_failed"}, "cleanup_state")
    _require_nullable_string(data.get("failure_reason"), "failure_reason")


def validate_write_lease_payload(data: dict[str, Any]) -> None:
    _require_allowed_keys(
        data,
        {
            "schema_version",
            "lease_id",
            "repo",
            "branch",
            "worktree",
            "job_id",
            "owner",
            "granted_at",
            "expires_at",
            "status",
            "release_reason",
        },
        "write lease",
    )
    _require_keys(
        data,
        [
            "schema_version",
            "lease_id",
            "repo",
            "branch",
            "worktree",
            "job_id",
            "owner",
            "granted_at",
            "expires_at",
            "status",
        ],
        "write lease",
    )
    if data["schema_version"] != "ai_factory.write_lease.v0":
        raise ValueError(f"unsupported write lease schema version: {data['schema_version']!r}")
    _require_pattern(data["lease_id"], _LEASE_ID_RE, "lease_id")
    _require_string(data["repo"], "repo")
    _require_string(data["branch"], "branch")
    _require_string(data["worktree"], "worktree")
    _require_pattern(data["job_id"], _JOB_ID_RE, "job_id")
    _require_string(data["owner"], "owner")
    _require_pattern(data["granted_at"], _TIMESTAMP_RE, "granted_at")
    _require_pattern(data["expires_at"], _TIMESTAMP_RE, "expires_at")
    _require_enum(data["status"], {"active", "released", "expired", "revoked"}, "status")
    _require_nullable_string(data.get("release_reason"), "release_reason")


def admit_job(job: SimulationJob, active_leases: list[WriteLease]) -> QueueDecision:
    validate_simulation_job_payload(job.to_dict())
    requires_write_lease = job.repo_scope.write_scope == "scoped_write"
    if not requires_write_lease:
        return QueueDecision(True, "read-safe admission", False)

    target_worktree = job.repo_scope.worktree or ""
    for lease in active_leases:
        if lease.status != "active":
            continue
        if lease.repo == job.repo_scope.repo and lease.worktree == target_worktree:
            return QueueDecision(False, f"active write lease already held by {lease.owner}", True)
    return QueueDecision(True, "scoped writer admitted; lease required", True)


def issue_write_lease(job: SimulationJob, owner: str, branch: str, ttl_minutes: int) -> WriteLease:
    if job.repo_scope.write_scope != "scoped_write":
        raise ValueError("write lease can only be issued for scoped_write jobs")
    granted_at = datetime.now(timezone.utc)
    expires_at = granted_at + timedelta(minutes=ttl_minutes)
    return WriteLease(
        lease_id=f"lease_{job.job_id}",
        repo=job.repo_scope.repo,
        branch=branch,
        worktree=job.repo_scope.worktree or "",
        job_id=job.job_id,
        owner=owner,
        granted_at=granted_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        expires_at=expires_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        status="active",
    )


def load_contract_schemas() -> dict[str, dict[str, Any]]:
    return {
        "simulation_job": _load_schema(SIMULATION_JOB_SCHEMA_PATH),
        "simulation_receipt": _load_schema(SIMULATION_RECEIPT_SCHEMA_PATH),
        "write_lease": _load_schema(WRITE_LEASE_SCHEMA_PATH),
    }
