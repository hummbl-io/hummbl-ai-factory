# AGENTS.md — hummbl-ai-factory

## Project

**hummbl-ai-factory** — AI Factory simulation queue, scheduler, worker, and field routing. Stdlib-only Python 3.11+.

## Scope

- In scope: Simulation job queue (`ai_factory_queue`), file-backed scheduler (`ai_factory_scheduler`), worker loop (`ai_factory_worker`), executor protocol (`ai_factory_executors`), field/surface extraction routing (`extraction_router`), free-tier model routing (`free_intelligence_router`), nexus field classification (`nexus_field_classifier`), greenfield repo template generator (`greenfield_repo_template`)
- Out of scope: Remote execution daemon, model inference, fleet orchestration runtime

## Provenance

Recovered from `founder-mode` branch `feat/devin/pre-commit-tailnet-uvlock-guards` (commit `c7c66068`) on 2026-08-18. The branch accumulated 126 unique files of unrelated work; only the 8 service files + 3 schema files + 4 test files in this repo are from that branch. Cross-imports rewritten from `founder_mode.services.<mod>` to flat `<mod>` imports. `SCHEMA_ROOT` and `REPO_ROOT` paths adjusted for the new package layout.

Original assessment: `C:\Users\Owner\.devin\docs\branch-assessment-pre-commit-tailnet-uvlock-guards.md`

## Setup

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[test]"
pytest hummbl_ai_factory/tests/ -v
```

## Testing

```bash
# Run the 4 existing test files
pytest hummbl_ai_factory/tests/ -v

# Run self-tests (6 of 8 service files have inline __main__ blocks)
python hummbl_ai_factory/ai_factory_queue.py
python hummbl_ai_factory/ai_factory_scheduler.py
python hummbl_ai_factory/ai_factory_worker.py
python hummbl_ai_factory/extraction_router.py
python hummbl_ai_factory/free_intelligence_router.py
python hummbl_ai_factory/nexus_field_classifier.py
python hummbl_ai_factory/greenfield_repo_template.py
```

## Known Gaps

- 5 of 8 service files have no test files (`ai_factory_queue`, `ai_factory_scheduler`, `ai_factory_worker`, `ai_factory_executors`, `greenfield_repo_template`). Follow-up task.
- Routing tables in `extraction_router.py` and `nexus_field_classifier.py` reference `founder-mode` as a target repo. These are historical data, not import paths. Update when routing config is refreshed.

## Conventions

- Python 3.11+ required
- Stdlib-only (no runtime dependencies)
- Commit format: Conventional Commits
- Branch naming: `type/agent/short-desc`
- Apache 2.0 license
