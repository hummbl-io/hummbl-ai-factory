# hummbl-ai-factory Roadmap

This document outlines the strategic direction and technical evolution of
the **hummbl-ai-factory** package.

---

## Current Status: v0.2.0 (Restored & Stabilized)

**Focus:** 14 stdlib modules, 3 JSON schemas, 5 CLI sub-tools, zero runtime
dependencies. Restored from archived founder-mode services 2026-09-07.

- ✅ **v0.1.0** — Placeholder repo on GitHub with README and LICENSE only.
- ✅ **v0.2.0** — Full source restore from founder-mode. 14 modules
  (extraction_router, nexus_field_classifier, free_intelligence_router,
  ai_factory_queue, ai_factory_scheduler, ai_factory_worker,
  ai_factory_executors, proposal_harness, proposal_loop,
  greenfield_repo_template, basen_tier, paths, machine_identity, cli).
  3 JSON schemas. 119 tests passing, 555 subtests. CI on GitHub Actions.
- ✅ **14 stdlib modules** across extraction routing, field classification,
  simulation queue, proposal pipeline, greenfield templates, and governance
  policy.
- ✅ **Zero third-party runtime dependencies** — stdlib only.

---

## Phase 1: Stabilization (v0.2.x)

**Focus:** Harden the restored code, fill test gaps, and stabilize the CLI
surface.

- [ ] **Test coverage audit** — verify all 14 modules have dedicated test
  files. Current: 8 test files for 14 modules.
- [ ] **Extraction router edge cases** — test all 8 field types, all 22
  routing rules, all 5 metastasis rules.
- [ ] **Schema validation round-trip** — validate that all 3 JSON schemas
  match their Python dataclass counterparts.
- [ ] **CLI integration tests** — test all 5 sub-tools end-to-end.
- [ ] **Blackfield denylist review** — audit the denylist for completeness
  and privacy guarantees.

---

## Phase 2: Queue & Worker Maturity (v0.3.0)

**Focus:** Production-ready simulation queue with real executor integration.

- [ ] **Executor plugin protocol** — formalize the `SimulationExecutor`
  protocol with registration, discovery, and error-handling contracts.
- [ ] **Worker pool isolation** — verify write-lease isolation across
  concurrent workers targeting the same repo/worktree.
- [ ] **Receipt bus integration** — wire simulation receipts to the HUMMBL
  bus for fleet-wide observability.
- [ ] **Retry policy enforcement** — implement retryable-failure detection
  and automatic re-enqueue per `RetryPolicy`.
- [ ] **Heartbeat liveness** — formalize heartbeat-based liveness detection
  and stale-worker recovery.

---

## Phase 3: Routing Intelligence (v0.4.0)

**Focus:** Smarter extraction routing and field classification.

- [ ] **Dynamic host discovery** — allow canonical hosts to be discovered
  at runtime rather than hard-coded only.
- [ ] **λ_aggregate production mode** — wire `compute_lambda()` to real
  necrosis scanner output instead of simplified live-material counts.
- [ ] **Field classifier confidence calibration** — tune heuristic thresholds
  against the 90+ repo fleet.
- [ ] **Greyfield zone detection** — improve file-level zone detection
  within greyfield repos (greenfield zone vs brownfield zone).
- [ ] **Free Intelligence operator expansion** — evaluate adding operators
  beyond the initial 12 (e.g., constraint mapping, scenario planning).

---

## Phase 4: Proposal Pipeline Integration (v0.5.0)

**Focus:** Deeper integration with fleet governance and review tooling.

- [ ] **Bus protocol v2** — upgrade peer-review bus messages to structured
  protocol with typed responses.
- [ ] **External reviewer integration** — support non-bus review channels
  (GitHub PR reviews, external review tools).
- [ ] **Artifact index sync** — synchronize proposal indexes across repos
  when proposals are finalized into ADRs/PRDs.
- [ ] **Kill-switch integration** — verify proposal-loop kill-switch
  integration with hummbl-governance's KillSwitch primitive.

---

## Phase 5: Formal Verification & Beyond

**Focus:** Formal verification and production maturity.

- **Formal verification** — TLA+ or similar modeling of the write-lease
  isolation logic and queue admission control.
- **Performance benchmarking** — stress-testing the extraction router and
  field classifier against the full 90+ repo fleet.
- **Python 3.14 CI** — add 3.14 to CI matrix once stable.
- **Distributed queue** — evaluate whether the file-backed scheduler should
  hand off to a real distributed queue system at scale.

---

_Copyright 2026 HUMMBL Research Institute. All rights reserved._
