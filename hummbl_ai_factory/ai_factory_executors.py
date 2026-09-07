from __future__ import annotations

"""Executor contracts and registry for AI Factory worker lanes."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from hummbl_ai_factory.ai_factory_queue import SimulationJob, SimulationReceipt, utc_now

REPO_ROOT = Path(__file__).parent.parent.parent


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class ExecutorContext:
    host: str
    owner: str
    worker_pool: str
    branch: str = ""


class SimulationExecutor(Protocol):
    name: str

    def run(self, job: SimulationJob, context: ExecutorContext) -> SimulationReceipt:
        ...


class ArtifactStubExecutor:
    """Default local executor that emits deterministic artifact stubs."""

    name = "artifact_stub"

    def __init__(self, *, repo_root: Path | None = None) -> None:
        self.repo_root = repo_root or REPO_ROOT

    def run(self, job: SimulationJob, context: ExecutorContext) -> SimulationReceipt:
        artifact_dir = self.repo_root / job.outputs.artifact_dir
        _ensure_dir(artifact_dir)

        summary_path = artifact_dir / "summary.md"
        findings_path = artifact_dir / "findings.json"
        manifest_path = artifact_dir / "artifact_manifest.json"

        summary_path.write_text(
            "\n".join(
                [
                    f"# Simulation {job.job_id}",
                    "",
                    f"- lane: {job.lane}",
                    f"- host: {context.host}",
                    f"- worker_pool: {job.worker_pool}",
                    f"- executor: {self.name}",
                    f"- requested_by: {job.requested_by}",
                    f"- completed_at: {utc_now()}",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        findings_path.write_text(
            json.dumps(
                {
                    "job_id": job.job_id,
                    "campaign_id": job.campaign_id,
                    "lane": job.lane,
                    "host": context.host,
                    "worker_pool": job.worker_pool,
                    "executor": self.name,
                    "status": "completed",
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        artifact_manifest = ["summary.md", "findings.json", "artifact_manifest.json"]
        manifest_path.write_text(json.dumps(artifact_manifest, indent=2) + "\n", encoding="utf-8")

        started_at = utc_now()
        completed_at = utc_now()
        return SimulationReceipt(
            job_id=job.job_id,
            campaign_id=job.campaign_id,
            lane=job.lane,
            worker_pool=job.worker_pool,
            host=context.host,
            status="completed",
            started_at=started_at,
            completed_at=completed_at,
            attempt=1,
            artifact_dir=job.outputs.artifact_dir,
            artifact_manifest=artifact_manifest,
            write_scope=job.repo_scope.write_scope,
            bus_receipt_posted=False,
            cleanup_state="released",
        )


class MarketMapPacketExecutor:
    """Executor that reads scenario/prompt packets and emits market-map packet artifacts."""

    name = "market_map_packet"

    def __init__(self, *, repo_root: Path | None = None) -> None:
        self.repo_root = repo_root or REPO_ROOT

    def run(self, job: SimulationJob, context: ExecutorContext) -> SimulationReceipt:
        scenario_path = self.repo_root / job.inputs.scenario_packet
        prompt_path = self.repo_root / job.inputs.prompt_pack
        scenario_text = scenario_path.read_text(encoding="utf-8")
        prompt_text = prompt_path.read_text(encoding="utf-8")

        artifact_dir = self.repo_root / job.outputs.artifact_dir
        _ensure_dir(artifact_dir)

        summary_path = artifact_dir / "market_map_summary.md"
        findings_path = artifact_dir / "market_map_findings.json"
        overview_path = artifact_dir / "packet_overview.json"

        scenario_headings = [
            line.strip()
            for line in scenario_text.splitlines()
            if line.lstrip().startswith("#")
        ]
        prompt_headings = [
            line.strip()
            for line in prompt_text.splitlines()
            if line.lstrip().startswith("#")
        ]
        overview = {
            "job_id": job.job_id,
            "campaign_id": job.campaign_id,
            "lane": job.lane,
            "host": context.host,
            "executor": self.name,
            "scenario_packet": job.inputs.scenario_packet,
            "prompt_pack": job.inputs.prompt_pack,
            "scenario": {
                "line_count": len(scenario_text.splitlines()),
                "char_count": len(scenario_text),
                "heading_count": len(scenario_headings),
                "headings": scenario_headings[:8],
            },
            "prompt": {
                "line_count": len(prompt_text.splitlines()),
                "char_count": len(prompt_text),
                "heading_count": len(prompt_headings),
                "headings": prompt_headings[:8],
            },
        }

        summary_path.write_text(
            "\n".join(
                [
                    f"# Market Map Packet {job.job_id}",
                    "",
                    f"- lane: {job.lane}",
                    f"- host: {context.host}",
                    f"- executor: {self.name}",
                    f"- scenario headings: {len(scenario_headings)}",
                    f"- prompt headings: {len(prompt_headings)}",
                    "",
                    "## Scenario Headings",
                    *([f"- {heading}" for heading in scenario_headings[:8]] or ["- none"]),
                    "",
                    "## Prompt Headings",
                    *([f"- {heading}" for heading in prompt_headings[:8]] or ["- none"]),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        findings_path.write_text(json.dumps(overview, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        overview_path.write_text(json.dumps(overview, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        artifact_manifest = [
            "market_map_summary.md",
            "market_map_findings.json",
            "packet_overview.json",
        ]
        started_at = utc_now()
        completed_at = utc_now()
        return SimulationReceipt(
            job_id=job.job_id,
            campaign_id=job.campaign_id,
            lane=job.lane,
            worker_pool=job.worker_pool,
            host=context.host,
            status="completed",
            started_at=started_at,
            completed_at=completed_at,
            attempt=1,
            artifact_dir=job.outputs.artifact_dir,
            artifact_manifest=artifact_manifest,
            write_scope=job.repo_scope.write_scope,
            bus_receipt_posted=False,
            cleanup_state="released",
        )


class ExecutorRegistry:
    def __init__(self) -> None:
        self._executors: dict[str, SimulationExecutor] = {}
        self._pool_defaults: dict[str, str] = {}
        self._lane_prefix_defaults: list[tuple[str, str]] = []

    def register(self, executor: SimulationExecutor, *, worker_pools: list[str] | None = None, lane_prefixes: list[str] | None = None) -> None:
        self._executors[executor.name] = executor
        for pool in worker_pools or []:
            self._pool_defaults[pool] = executor.name
        for prefix in lane_prefixes or []:
            self._lane_prefix_defaults.append((prefix, executor.name))
        self._lane_prefix_defaults.sort(key=lambda item: len(item[0]), reverse=True)

    def get(self, name: str) -> SimulationExecutor:
        if name not in self._executors:
            raise KeyError(f"unknown executor: {name}")
        return self._executors[name]

    def resolve_name(self, job: SimulationJob, preferred: str | None = None) -> str:
        if preferred is not None:
            self.get(preferred)
            return preferred
        for prefix, executor_name in self._lane_prefix_defaults:
            if job.lane.startswith(prefix):
                return executor_name
        if job.worker_pool in self._pool_defaults:
            return self._pool_defaults[job.worker_pool]
        if "artifact_stub" in self._executors:
            return "artifact_stub"
        raise KeyError(f"no executor registered for worker_pool={job.worker_pool!r} lane={job.lane!r}")

    def resolve(self, job: SimulationJob, preferred: str | None = None) -> SimulationExecutor:
        return self.get(self.resolve_name(job, preferred=preferred))


def build_default_executor_registry() -> ExecutorRegistry:
    registry = ExecutorRegistry()
    market_map = MarketMapPacketExecutor()
    registry.register(
        market_map,
        lane_prefixes=["simulations/market-map/"],
    )
    artifact = ArtifactStubExecutor()
    registry.register(
        artifact,
        worker_pools=["steady_read", "surge_burst", "writer_guarded", "gpu_admitted"],
    )
    return registry
