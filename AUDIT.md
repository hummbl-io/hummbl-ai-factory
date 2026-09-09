# Repository Audit Report

**Date:** 2026-09-07
**Repository:** `hummbl-io/hummbl-ai-factory`
**Package:** hummbl-ai-factory v0.2.0
**Python:** 3.11+
**Test suite:** 119 tests, 555 subtests, all passing
**Scope:** Full audit post-restoration from founder-mode

---

## Executive Summary

The codebase is well-structured with strong fundamentals: zero runtime
dependencies, consistent stdlib-only patterns, frozen dataclasses for
queue contracts, and comprehensive routing logic. The restoration from
founder-mode landed cleanly with all 14 modules importable and tests
passing. The audit identified **0 critical**, **2 high**, **5 medium**, and
**3 low** severity findings.

---

## HIGH Findings

### H1. Test coverage gaps — 6 of 14 modules lack dedicated test files

The following modules have no dedicated test file in `tests/`:
- `ai_factory_executors.py` — executor contracts and registry
- `ai_factory_scheduler.py` — file-backed scheduler
- `ai_factory_worker.py` — worker loop
- `machine_identity.py` — machine identity resolver
- `greenfield_repo_template.py` — greenfield repo creation (partially covered
  via `test_basen_and_greenfield.py`)
- `proposal_harness.py` — proposal lifecycle (partially covered via
  `test_proposal_loop.py`)

**Fix:** Add dedicated test files for each module, covering normal operation,
failure modes, and edge cases.

### H2. CI uses `unittest discover` instead of `pytest`

The CI workflow (`.github/workflows/ci.yml`) runs `python -m unittest discover
-s tests -q` while the README and AGENTS.md reference `python -m pytest tests
-q`. The test suite includes pytest-style fixtures (`conftest.py`) that
`unittest discover` may not execute correctly.

**Fix:** Align CI to use `python -m pytest tests -q` or verify that
`unittest discover` correctly discovers and runs all 119 tests including
pytest fixtures.

---

## MEDIUM Findings

### M1. No CODEOWNERS file

The repo has no `CODEOWNERS` file. The AGENTS.md identifies `grok-build` as
engineering owner and the operator as final authority, but there is no
machine-readable ownership mapping.

**Fix:** Add a `CODEOWNERS` file mapping `*` to the engineering owner.

### M2. Optional imports in `proposal_loop.py` silently degrade

`proposal_loop.py` wraps `founder_mode.bus.bus_writer`,
`founder_mode.cognition.ledger_writer`, and
`founder_mode.services.kill_switch_core` in try/except ImportError blocks
that silently degrade to no-ops. This is intentional for stdlib portability
but means the loop runs without bus, ledger, or kill-switch in isolation.

**Fix:** Document the degraded-mode behavior in the module docstring and
log a warning when optional dependencies are not found (currently only
`log.debug`).

### M3. `extraction_router.py` has 698 lines in a single module

The extraction router is a large module containing configuration tables,
routing rules, field-type configs, core functions, and CLI in a single file.
While functional, it is approaching the limit of comfortable single-file
maintenance.

**Fix:** Consider splitting into `extraction_router_config.py` (tables) and
`extraction_router.py` (logic) in a future refactor.

### M4. `nexus_field_classifier.py` blackfield denylist is hard-coded

The blackfield name patterns list (28 entries) is hard-coded in the
classifier. Adding or removing entries requires a code change and PR.

**Fix:** This is intentional (privacy policy as code), but the list should
be reviewed periodically for accuracy and completeness.

### M5. No coverage threshold enforced

`pyproject.toml` has `[tool.pytest.ini_options]` with `testpaths` and
`pythonpath` but no coverage configuration or `--cov-fail-under` threshold.

**Fix:** Add coverage configuration and a minimum threshold (e.g., 70%) to
CI once dedicated test files exist for all modules.

---

## LOW Findings

### L1. `__pycache__` directories present in package

`hummbl_ai_factory/__pycache__/` and `hummbl_ai_factory/tests/__pycache__/`
exist on disk. These should be in `.gitignore` (they are) and not committed.

**Fix:** Verify `.gitignore` covers all `__pycache__` paths. No action needed
if not tracked in git.

### L2. `hummbl_ai_factory/tests/` directory inside the package

There is a `tests/` directory inside `hummbl_ai_factory/` (containing only
`__pycache__` files) in addition to the top-level `tests/` directory. This
is a restoration artifact.

**Fix:** Remove `hummbl_ai_factory/tests/` if it contains only stale
`__pycache__` files.

### L3. Dual LICENSE files

The repo has both `LICENSE` and `LICENSE-APACHE` (and `LICENSE-MIT`). The
`pyproject.toml` declares `license = {text = "Apache-2.0"}`. The MIT license
file may be a leftover from a dual-license template.

**Fix:** Verify which license files are needed. If Apache-2.0 only, remove
`LICENSE-MIT` or document why it is retained.

---

## Infrastructure Summary

| Component | Status | Notes |
|-----------|--------|-------|
| pyproject.toml | Good | Correct packaging, zero deps, Python 3.11+ |
| CI (ci.yml) | Needs fix | Uses unittest discover; should use pytest (see H2) |
| .gitignore | Good | Comprehensive patterns |
| LICENSE | Good | Apache 2.0 (verify dual-license need — see L3) |
| AGENTS.md | Good | Accurate scope and conventions |
| SECURITY.md | Good | Private reporting via GitHub advisories |
| schemas/ | Good | 3 JSON schemas, versioned |
| docs/ | Good | AUDIT-2026-08-23.md, RESTORE-2026-09-07.md |

## Test Suite Summary

| Metric | Value |
|--------|-------|
| Test files | 8 |
| Total tests | 119 |
| Subtests | 555 |
| Pass rate | 100% |
| Modules with dedicated tests | 8/14 |
| Runtime | < 3s |

## Conventions Compliance

| Convention | Status |
|------------|--------|
| Python 3.11+ | Pass |
| Zero runtime deps | Pass (verified: no dependencies in pyproject.toml) |
| Stdlib only | Pass (no third-party imports in hummbl_ai_factory/) |
| Apache 2.0 | Pass |
| Conventional Commits | Pass (documented in AGENTS.md) |
| Portable paths | Pass (HUMMBL_PROJECTS_DIR / HUMMBL_AGENTS_DIR) |
| No AI commit attribution | Pass (documented in AGENTS.md) |

---

## Recommended Priority

1. **High:** H1 (test coverage gaps), H2 (CI runner mismatch)
2. **Medium:** M1 (CODEOWNERS), M2 (degraded-mode logging), M5 (coverage
   threshold)
3. **Low:** L2 (stale tests dir), L3 (dual license files)
