# CLAUDE.md

## Project

**hummbl-ai-factory** — governed extraction routing, field classification,
simulation-queue contracts, proposal harness, and greenfield repo templates.
v0.2.0, 14 stdlib modules, zero third-party runtime dependencies.

Stdlib-only Python 3.11+ package restored from `hummbl-io/founder-mode` on
2026-09-07. Provides extraction routing to 10 canonical hosts, 8-field repo
classification, simulation job/receipt/lease contracts, a proposal-to-ADR
pipeline, and greenfield repo scaffolding.

## Commands

```bash
# Install
pip install -e .

# Run tests
python -m pytest tests -q

# CLI
python -m hummbl_ai_factory extract route --source-repo scavenger-mode --primitive-type fleet_doctrine --maturity alpha
python -m hummbl_ai_factory classify classify --path path/to/repo
python -m hummbl_ai_factory greenfield list-templates
python -m hummbl_ai_factory proposal-loop --status
python -m hummbl_ai_factory queue list
```

## Modules (14)

| Category | Modules |
|---|---|
| Extraction & Routing | `extraction_router` (10 hosts, 22 routing rules, 5 metastasis rules), `nexus_field_classifier` (8 field types, 8 heuristics, blackfield denylist) |
| Reasoning | `free_intelligence_router` (12 mental-model operators, lexicon, vernacular) |
| Simulation Queue | `ai_factory_queue` (dataclasses + validators), `ai_factory_scheduler` (file-backed queue), `ai_factory_worker` (worker loop + heartbeats), `ai_factory_executors` (executor registry + stubs) |
| Proposal Pipeline | `proposal_harness` (DRAFT → FINALIZED state machine), `proposal_loop` (background tick loop) |
| Greenfield Templates | `greenfield_repo_template` (6 templates) |
| Governance Policy | `basen_tier` (Tier 0-3 classifier) |
| Infrastructure | `paths` (portable roots), `machine_identity` (host resolver), `cli` (unified entry point) |

## JSON Schemas (3)

| Schema | Version |
|---|---|
| `schemas/ai_factory/simulation_job.schema.json` | `ai_factory.simulation_job.v0` |
| `schemas/ai_factory/simulation_receipt.schema.json` | `ai_factory.simulation_receipt.v0` |
| `schemas/ai_factory/write_lease.schema.json` | `ai_factory.write_lease.v0` |

## CI

- **GitHub Actions:** `.github/workflows/ci.yml`, `ubuntu-latest`, Python
  3.11 via actions/setup-python@v4, `python -m unittest discover -s tests -q`.

## Key Conventions

- Python 3.11+ required
- Zero third-party runtime dependencies (stdlib only)
- All modules independently importable from `hummbl_ai_factory`
- Apache 2.0 license
- Conventional Commits; branch: `type/grok-build/short-desc`
- No AI agent attribution in commit metadata or trailers
- Git author for agent commits: `grok-build <grok-build@agents.hummbl.io>`
- Paths via `HUMMBL_PROJECTS_DIR` / `HUMMBL_AGENTS_DIR`, never hardcoded
- Verify: `python -m pytest tests -q` before commit
- Never commit credentials or tokens
