# HUMMBL AI Factory

Stdlib-only Python 3.11+ package for governed extraction routing, field
classification, simulation-queue contracts, proposal harness, and greenfield
repo templates.

Owner: `grok-build` (engineering). Operator remains final authority.

## Install

```bash
pip install -e .
python -m pytest tests -q
```

## CLI

```bash
python -m hummbl_ai_factory extract route --source-repo scavenger-mode --primitive-type fleet_doctrine --maturity alpha
python -m hummbl_ai_factory classify classify --path path/to/repo
python -m hummbl_ai_factory greenfield list-templates
python -m hummbl_ai_factory proposal-loop --status
```

## Paths

No Anvil-absolute homes in runtime config. Override:

- `HUMMBL_PROJECTS_DIR` (or `PROJECTS_DIR`) — sibling repo root, default `~/PROJECTS`
- `HUMMBL_AGENTS_DIR` — skills/guardrails root, default `~/.agents`

## Layout

- `hummbl_ai_factory/` — package
- `schemas/ai_factory/` — simulation job / receipt / lease JSON schemas
- `tests/` — unittest + pytest

## Status

Restored 2026-09-07 from archived `hummbl-io/founder-mode` services after the
GitHub checkout lost its `.py` sources. Engineered as a portable package on
`type/grok-build/restore-ai-factory-sources`.
