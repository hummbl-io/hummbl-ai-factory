# Changelog

All notable changes to **hummbl-ai-factory** are documented here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
Versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added

- **17-doc governance stack** — full HUMMBL governance documentation set:
  CONSTITUTION.md, KRINEIA.md, DOCTRINE.md, PRIMITIVES.md, ROADMAP.md,
  AUDIT.md, SCAVENGE.md, CLAUDE.md, CHANGELOG.md, CONTRIBUTING.md,
  CODE_OF_CONDUCT.md, TRADEMARK.md, COMMERCIAL_USE.md, BRAND_GUIDELINES.md.
  AGENTS.md, README.md, and SECURITY.md already existed.

### Changed

- Nothing yet.

---

## [0.2.0] — 2026-09-07

### Added

- **Full source restoration** from archived `hummbl-io/founder-mode` services
  after the GitHub checkout lost its `.py` sources. Restoration landed on
  branch `type/grok-build/restore-ai-factory-sources`.
- **14 stdlib modules**:
  - `extraction_router.py` — multi-target scavenging router with 10 canonical
    hosts, 22 routing rules, 5 metastasis rules, and 8 field-type configs.
  - `nexus_field_classifier.py` — auto-detect field type from repo metadata
    with 8 heuristics and blackfield privacy denylist.
  - `free_intelligence_router.py` — reasoning audit engine with 12 canonical
    mental-model operators, lexicon, and profile-specific vernacular.
  - `ai_factory_queue.py` — simulation-queue contract helpers with frozen
    dataclasses and payload validators.
  - `ai_factory_scheduler.py` — file-backed scheduler with append-only event
    logs and priority-ordered queue.
  - `ai_factory_worker.py` — worker loop with heartbeat files and stale-peer
    pruning.
  - `ai_factory_executors.py` — executor registry with ArtifactStub and
    MarketMapPacket executors.
  - `proposal_harness.py` — proposal-to-ADR/PRD pipeline with self-review
    and peer-review coordination.
  - `proposal_loop.py` — background tick loop orchestrator with kill-switch
    awareness.
  - `greenfield_repo_template.py` — greenfield repo scaffolding with 6
    templates.
  - `basen_tier.py` — BaseN tier classifier (governance policy as code).
  - `paths.py` — portable filesystem roots via environment variables.
  - `machine_identity.py` — machine identity resolver for cross-host bus.
  - `cli.py` — unified CLI entry point dispatching to 5 sub-tools.
- **3 JSON schemas** under `schemas/ai_factory/`: simulation_job,
  simulation_receipt, write_lease.
- **`pyproject.toml`** with setuptools build, `hummbl-ai-factory` CLI
  entry point, Python 3.11+ requirement, Apache-2.0 license.
- **CI workflow** (`.github/workflows/ci.yml`) on GitHub Actions, Python 3.11.
- **8 test files** with 119 tests and 555 subtests, all passing.

### Changed

- `__version__` set to `0.2.0`.
- Imports rewritten from `founder_mode.*` to `hummbl_ai_factory.*`.
- State paths rewritten from founder-mode `_state` to repo-local
  `_state/control_plane/ai_factory`.

---

## [0.1.0] — 2026-08-23

### Added

- Initial placeholder repo on GitHub with README.md and LICENSE (Apache 2.0).
- README described bootstrap/portfolio-hygiene baseline.

---

[0.2.0]: https://github.com/hummbl-io/hummbl-ai-factory/releases/tag/v0.2.0
[0.1.0]: https://github.com/hummbl-io/hummbl-ai-factory/releases/tag/v0.1.0
