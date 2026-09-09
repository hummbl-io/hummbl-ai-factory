# SCAVENGE.md — hummbl-ai-factory

## Status

**ACTIVE** — this repo is a live, maintained package.

This repo is not archived or in scavenger mode. It is the active home of the
hummbl-ai-factory package, restored 2026-09-07 from archived founder-mode
services and under active development.

## Provenance

This repo was restored from `hummbl-io/founder-mode` on 2026-09-07 after
the GitHub checkout lost its `.py` sources. The restoration receipt is
documented in `docs/RESTORE-2026-09-07.md`. The restoration landed on branch
`type/grok-build/restore-ai-factory-sources`.

## Scavenging from this repo

Other repos may scavenge from hummbl-ai-factory. The following modules are
stable extraction targets:

| Module | Primitive type | Maturity | Scavenges to |
|---|---|---|---|
| `extraction_router.py` | factory_engine | beta | hummbl-kernel-factory |
| `nexus_field_classifier.py` | cognitive_governance_service | beta | hummbl-governance, unified-frameworks |
| `free_intelligence_router.py` | base120_model | stable | hummbl-governance, hummbl-starter-kit, hummbl-research |
| `basen_tier.py` | guardrail_rule | beta | .agents, founder-mode |
| `ai_factory_queue.py` | corpus_schema | beta | unified-frameworks |

Use `python -m hummbl_ai_factory extract route --source-repo hummbl-ai-factory
--primitive-type <type> --maturity <maturity>` to generate a routing
decision and receipt before extracting.

## What is NOT here

- `CANONICAL.md` registry — not landed (scavenged only from founder-mode)
- founder-mode `_state` paths — rewritten to repo-local
  `_state/control_plane/ai_factory`
- Primary `PROJECTS/hummbl-ai-factory` checkout may still be hollow (restore
  lives in a worktree)
