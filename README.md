# HUMMBL AI Factory

## Purpose

Architecture and operating plans for producing governed AI agents, skills, evaluations, and deployment lanes.

## Status

Runtime sources restored 2026-09-07 on `type/grok-build/restore-ai-factory-sources` from archived `hummbl-io/founder-mode` services. The GitHub checkout had lost all `.py` files and kept only `__pycache__`.

Verified locally (no commit): `python -c "import hummbl_ai_factory"` and `pytest tests` → 120 passed, 555 subtests.

Source of restored modules: scavenged copies under `~/.agents/scavenged/2026-09-07_founder-mode/services/`. `proposal_loop.py` restored with optional bus/kill-switch adapters.

## Governance

- Maintained under HUMMBL Gitea governance on Anvil.
- Changes should use branches, pull requests, and bus receipts for consequential updates.
- Do not add secrets, credentials, private keys, or unreviewed vendor code.

## Next Actions

1. Define the repo owner and maintenance agent.
2. Add the canonical source-of-truth note if this repo mirrors another surface.
3. Land restored sources with operator commit ask; primary checkout is still hollow.
4. Re-run portfolio scoring after the first substantive implementation pass.
