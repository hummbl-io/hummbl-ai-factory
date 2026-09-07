# AGENTS.md — hummbl-ai-factory

## Project

**hummbl-ai-factory** — governed extraction, classification, and simulation-queue
package. Stdlib-only, Python 3.11+.

Engineering owner: `grok-build`. Operator is OWNER.

## Scope

- In scope: `hummbl_ai_factory/`, `tests/`, `schemas/`, package docs, CI.
- Out of scope: mutating dirty `.agents` governance, oss explore-audit lanes,
  deleting founder-mode checkouts.

## Conventions

- Conventional Commits. Branch: `type/grok-build/short-desc`.
- No vendor attribution in commit messages.
- Git author: `grok-build <grok-build@agents.hummbl.io>` for agent commits.
- Verify: `python -m pytest tests -q` before commit.
- Paths via `HUMMBL_PROJECTS_DIR` / `HUMMBL_AGENTS_DIR`, never hardcoded machine homes.
- Never commit credentials or tokens.
