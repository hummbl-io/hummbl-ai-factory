# HUMMBL AI Factory Primitives — Complete Reference

**Version:** v0.2.0
**Existing modules:** 14 (M1-M14)
**JSON schemas:** 3 (simulation_job, simulation_receipt, write_lease)
**CLI sub-tools:** 5 (extract, classify, greenfield, proposal-loop, queue)

This document is the canonical reference for all hummbl-ai-factory modules
and schemas.

---

## Modules (M1-M14)

### Extraction & Routing (M1-M2)

| ID | Module | Description | Key functions |
|---|---|---|---|
| M1 | `extraction_router.py` | Multi-target scavenging router. Determines where extracted primitives should be scavenge-routed based on primitive_type, sensitivity_tier, maturity, source_repo, and field_type. 10 canonical hosts, 22 routing rules, 5 metastasis rules, 8 field-type configs. | `route_extraction()`, `compute_lambda()`, `normalize_weights()` |
| M2 | `nexus_field_classifier.py` | Auto-detect field type from repo metadata. 8-field classification per FIELD_TAXONOMY_DOCTRINE_2026-06-18. 8 heuristics with priority ordering. Blackfield denylist for privacy protection. | `classify_repo()`, `batch_classify()`, `is_blackfield_name()`, `surface_kind_for_name()` |

### Reasoning & Intelligence (M3)

| ID | Module | Description | Key functions |
|---|---|---|---|
| M3 | `free_intelligence_router.py` | Free Intelligence Reasoning Audit Engine v0.1. 12 canonical mental-model operators (first principles, inversion, second-order thinking, opportunity cost, Pareto, base rates, systems thinking, pre-mortem, regret minimization, expected value, optionality, stakeholder mapping). Lexicon maps natural language to operators. Profile-specific vernacular (founder, operator, consumer, builder, team). | `audit()`, `operator()`, `validate()` |

### Simulation Queue (M4-M7)

| ID | Module | Description | Key functions |
|---|---|---|---|
| M4 | `ai_factory_queue.py` | Stdlib-only contract helpers for the simulation queue. Frozen dataclasses for SimulationJob, SimulationReceipt, WriteLease, and sub-structures. Payload validators with pattern, enum, and key-set enforcement. Write-lease admission logic. | `validate_simulation_job_payload()`, `validate_simulation_receipt_payload()`, `validate_write_lease_payload()`, `admit_job()`, `issue_write_lease()` |
| M5 | `ai_factory_scheduler.py` | File-backed scheduler surface. Append-only event logs for jobs and leases. Materialized JSON state. Enqueue, admit-next, start, complete lifecycle. Priority-ordered queue. | `AIFactoryScheduler` class: `enqueue_job()`, `admit_next_job()`, `start_job()`, `complete_job()`, `list_jobs()` |
| M6 | `ai_factory_worker.py` | Worker loop for the simulation scheduler. Polls for admitted jobs, resolves executors, runs them, records receipts. Heartbeat files for liveness. Stale-peer heartbeat pruning. Thread-safe start/stop. | `AIFactoryWorker` class: `run_once()`, `run_forever()`, `start()`, `stop()` |
| M7 | `ai_factory_executors.py` | Executor contracts and registry. Protocol-based SimulationExecutor. ArtifactStubExecutor (deterministic stubs). MarketMapPacketExecutor (scenario/prompt packet analysis). Lane-prefix and worker-pool default resolution. | `ExecutorRegistry`, `build_default_executor_registry()`, `ArtifactStubExecutor`, `MarketMapPacketExecutor` |

### Proposal Pipeline (M8-M9)

| ID | Module | Description | Key functions |
|---|---|---|---|
| M8 | `proposal_harness.py` | Proposal-to-ADR/PRD pipeline with self-review and peer-review coordination. State machine: DRAFT → SELF_REVIEW → PEER_REVIEW_PENDING → PEER_REVIEW_IN_PROGRESS → APPROVED → FINALIZED. 4 self-review grills (protocol, evidence, operator-intent, public-claims). Bus-based peer review. Index management. | `ProposalHarness` class: `create_proposal()`, `run_self_review()`, `request_peer_review()`, `track_peer_reviews()`, `finalize_as_artifact()` |
| M9 | `proposal_loop.py` | Proposal background loop orchestrator. Tick loop: push (scan + self-review + index + peer-review request), pull (check bus for responses), act (finalize approved), verify (validate artifact). Kill-switch aware. Bus writer and ledger optional. | `run_loop()`, `LoopConfig.from_env()`, `_run_once()`, `_print_status()`, `_print_pending()` |

### Greenfield Templates (M10)

| ID | Module | Description | Key functions |
|---|---|---|---|
| M10 | `greenfield_repo_template.py` | Create new local repos with proper greenfield rules. 6 templates (cognitive_governance, infrastructure, research, consumer_product, agent_runtime, experimental). Auto-generates README, AGENTS.md, .gitignore, LICENSE. Apache-2.0 for Base120, proprietary for BaseN. | `create_repo()`, `main()` |

### Governance Policy (M11)

| ID | Module | Description | Key functions |
|---|---|---|---|
| M11 | `basen_tier.py` | BaseN tier classifier — governance policy as code. Classifies tool calls into Tier 0 (reads), Tier 1 (writes), Tier 2 (governed decisions), Tier 3 (chains). Hard-coded frozensets, not config. | `classify()`, `classify_with_context()`, `is_read()`, `is_governed()` |

### Infrastructure (M12-M14)

| ID | Module | Description | Key functions |
|---|---|---|---|
| M12 | `paths.py` | Portable filesystem roots. Resolves `HUMMBL_PROJECTS_DIR` / `PROJECTS_DIR` and `HUMMBL_AGENTS_DIR`. No hardcoded Anvil homes. | `projects_root()`, `agents_root()`, `schema_dir()` |
| M13 | `machine_identity.py` | Machine identity resolver for cross-host bus messages. Checks MACHINE_ID, COMPUTERNAME, HOSTNAME env vars, then platform.node(). | `current_machine_name()` |
| M14 | `cli.py` | Unified CLI entry point. Dispatches to sub-tools: extract, classify, greenfield, proposal-loop, queue. | `main()` |

---

## JSON Schemas

| Schema | Path | Version | Description |
|---|---|---|---|
| Simulation Job | `schemas/ai_factory/simulation_job.schema.json` | `ai_factory.simulation_job.v0` | Contract for a simulation job: job_id, campaign_id, lane, inputs, outputs, budget, retry_policy, governance, observability |
| Simulation Receipt | `schemas/ai_factory/simulation_receipt.schema.json` | `ai_factory.simulation_receipt.v0` | Completion receipt for a simulation job: status, artifact_manifest, write_scope, cleanup_state |
| Write Lease | `schemas/ai_factory/write_lease.schema.json` | `ai_factory.write_lease.v0` | Exclusive write lease for a scoped-write job: repo, branch, worktree, expiry |

---

## CLI Sub-Tools

| Tool | Command | Module | Description |
|---|---|---|---|
| extract | `python -m hummbl_ai_factory extract route ...` | `extraction_router.py` | Route an extraction to target host(s) |
| classify | `python -m hummbl_ai_factory classify classify ...` | `nexus_field_classifier.py` | Classify a repo's field type |
| greenfield | `python -m hummbl_ai_factory greenfield create ...` | `greenfield_repo_template.py` | Create a new greenfield repo |
| proposal-loop | `python -m hummbl_ai_factory proposal-loop --status` | `proposal_loop.py` | Run or inspect the proposal loop |
| queue | `python -m hummbl_ai_factory queue enqueue ...` | `ai_factory_scheduler.py` | Manage the simulation queue |

---

## Canonical Hosts (10)

| Host | Weight | Sensitivity Allowed | Surface |
|---|---|---|---|
| hummbl-governance | 0.30 | Base120, Domain120 | PyPI package + Gitea source |
| founder-mode | 0.15 | Base120, Domain120, BaseN | Internal fleet doctrine + docs |
| ownward-app | 0.25 | Base120 | Consumer voice app |
| hummbl-starter-kit | 0.05 | Base120 | Onboarding templates + methodology cards |
| unified-frameworks | 0.20 | Base120 | Corpus schemas + packet formats + protocols |
| hummbl-kernel-factory | 0.10 | Base120 | Meta-kernel generator templates |
| hummbl-bus | 0.10 | Base120 | Bus protocol spec + bridge implementations |
| hummbl-research | 0.05 | Base120 | Academic papers + publications |
| .agents | 0.05 | Base120, Domain120 | Machine-local skills + guardrails + configs |
| anvil-ci | 0.05 | Base120 | CI workflows + integration tests |

---

## See also

- `docs/AUDIT-2026-08-23.md` — initial repo audit (placeholder state)
- `docs/RESTORE-2026-09-07.md` — restoration receipt from founder-mode
