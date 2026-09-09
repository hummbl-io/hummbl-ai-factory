# CONSTITUTION.md — hummbl-ai-factory

**Status:** v0.1
**Steward:** HUMMBL Research Institute
**Approving human:** Reuben Bowlby
**Standard:** HUMMBL Repo Standard v0.1
**Source of record:** git

## 1. Identity

`hummbl-io/hummbl-ai-factory` — governed extraction routing, field
classification, simulation-queue contracts, proposal harness, and greenfield
repo templates. Stdlib-only Python 3.11+ package (v0.2.0), zero third-party
runtime dependencies. Restored 2026-09-07 from archived `hummbl-io/founder-mode`
services after the GitHub checkout lost its `.py` sources.

- **Class:** library
- **Visibility:** public
- **License:** Apache-2.0
- **Validation:** `python -m pytest tests -q`

## 2. Scope

This constitution operates under the HUMMBL Repo Standard and the
operating-environment constitution on the host machine. This constitution may
be stricter than both, never weaker.

## 3. Protected invariants

These invariants are constitutionally protected. They cannot be changed,
weakened, or conditionally suspended without a constitutional amendment (§7),
a KRINEIA receipt, and human approval.

1. **Zero third-party runtime dependencies.** The runtime dependency set is
   empty. All modules use Python stdlib only. Adding a third-party runtime
   dependency is a constitutional violation.
2. **Stdlib-only extraction routing.** The extraction router and field
   classifier operate on stdlib only — no `subprocess` calls to external
   tools, no network calls, no shell-out to language runtimes other than
   `git` for remote detection. Breaking this is a violation.
3. **Blackfield privacy absolute.** The blackfield denylist in
   `nexus_field_classifier.py` is a privacy boundary. Blackfield repos are
   never scanned, never reported by name, and never recursed into. Weakening
   blackfield protection is a violation.
4. **Simulation-queue contract stability.** The JSON schemas under
   `schemas/ai_factory/` (`simulation_job`, `simulation_receipt`,
   `write_lease`) are versioned contracts. Breaking changes require a major
   version bump and a migration plan.
5. **Apache-2.0 license.** The license is Apache-2.0, unchanged. No
   proprietary license may be introduced.
6. **Receipt integrity.** The Krineia chain (`_receipts/krineia/primary.jsonl`)
   is append-only and SHA-256-chained. No operator may rewrite history except
   via the documented `cut` operator.
7. **Portable paths.** All filesystem paths resolve through
   `HUMMBL_PROJECTS_DIR` / `HUMMBL_AGENTS_DIR` environment variables. No
   hardcoded Anvil-absolute homes in runtime code. Breaking portability is a
   violation.
8. **No AI agent commit attribution.** AI agents may assist but must not be
   credited in Git commit authorship metadata or commit-message trailers.

## 4. Normative files

The following files are normative. Edits require steward review:

- `CONSTITUTION.md`
- `KRINEIA.md`
- `AGENTS.md`
- `pyproject.toml`
- `schemas/ai_factory/*.schema.json`

## 5. Authority

- **Steward:** HUMMBL Research Institute
- **Approving human:** Reuben Bowlby
- **Engineering owner:** `grok-build`
- **Agent operating contract:** `AGENTS.md`
- **Receipt manifest:** `KRINEIA.md`

## 6. Receipt-triggering changes

The following changes require a KRINEIA receipt before admission:

- Any edit to `CONSTITUTION.md`, `KRINEIA.md`, or `AGENTS.md`
- Any change to a protected invariant (Section 3)
- Any change to `schemas/ai_factory/*.schema.json` that alters the contract
- Any change to the blackfield denylist in `nexus_field_classifier.py`
- Any change to `CANONICAL_HOSTS` or `ROUTING_RULES` in `extraction_router.py`
- Any change to `pyproject.toml` that alters the dependency contract
- Any release or version bump

## 7. Amendment

Changes to this constitution require: a PR, an ADR under `docs/adr/`, a
KRINEIA receipt, and human approval (Reuben Bowlby). Breaking changes bump
this constitution's version (SemVer) and trigger a fleet re-audit of all
repos consuming this repo's outputs.
