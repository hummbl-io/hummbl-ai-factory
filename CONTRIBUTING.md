# Contributing to hummbl-ai-factory

Thank you for considering contributing to hummbl-ai-factory. This project is
intentionally small, focused, and stdlib-only. Every line of code is
load-bearing.

---

## Before You Start

1. **Read the design philosophy:** Every module must be independently
   importable, stdlib-only, and portable (no hardcoded machine paths). If
   your contribution introduces a third-party dependency, it will be rejected
   unless there is an extraordinary justification.
2. **Open an issue first:** For new modules, breaking changes to routing
   rules or schemas, or architectural questions. Bug fixes and documentation
   improvements do not require an issue.
3. **Check existing issues:** Someone may already be working on the same
   thing.

---

## Development Setup

```bash
# Clone
git clone https://github.com/hummbl-io/hummbl-ai-factory.git
cd hummbl-ai-factory

# Install (editable, no test extras needed — stdlib only)
pip install -e .

# Run tests
python -m pytest tests -q
```

---

## What We're Looking For

### High Priority

- **Bug fixes** in existing modules (extraction router, field classifier,
  queue contracts)
- **Test coverage** for the 6 modules lacking dedicated test files (see
  AUDIT.md H1)
- **Documentation** improvements (docstrings, examples, README clarity)
- **Schema validation** edge cases for simulation job/receipt/lease
  contracts

### Medium Priority

- **New routing rules** for primitive types not yet covered
- **Field classifier heuristic tuning** against the 90+ repo fleet
- **Executor implementations** beyond ArtifactStub and MarketMapPacket

### Low Priority / Likely Rejected

- **New dependencies** — almost certainly rejected. The stdlib-only
  constraint is non-negotiable.
- **Dashboards or UIs** — out of scope. This is a library, not an
  application.
- **Style-only changes** (reformatting, renaming) — unless part of a
  larger PR.

---

## Pull Request Process

1. **Branch naming:** `type/grok-build/short-desc` — e.g.,
   `fix/grok-build/queue-lease-isolation`, `docs/grok-build/routing-rules`
2. **Commit format:** Conventional Commits — `fix:`, `feat:`, `docs:`,
   `test:`, `refactor:`
3. **No AI agent attribution:** Do not add `Co-authored-by`,
   `Generated-by`, `Authored-with`, or equivalent AI/vendor/agent
   attribution to commits. Agent activity belongs in internal receipts,
   bus messages, handoffs, or PR notes, not commit credit.
4. **PR description:** Include:
   - What changed and why
   - Test plan (commands you ran)
   - Any breaking changes
5. **Tests must pass:** `python -m pytest tests -q`
6. **One concern per PR:** Do not bundle unrelated changes.

---

## Code Standards

### Python

- Python 3.11+ syntax only
- Type hints required for public functions
- Docstrings for all modules and public functions
- No `print()` statements in production code — use logging

### Testing

- Every new module needs tests in `tests/`
- Every bug fix needs a regression test
- Test fixtures in `tests/fixtures/` (JSON, etc.)

### Paths

- All filesystem paths resolve through `HUMMBL_PROJECTS_DIR` /
  `HUMMBL_AGENTS_DIR` environment variables
- Never hardcode machine homes (e.g., `C:\Users\Owner\PROJECTS`)

---

## Module Design Checklist

If you're proposing a new module, verify it meets these criteria:

- [ ] Solves a problem that existing modules do not solve
- [ ] Can be used independently (no required imports from other HUMMBL
  modules beyond stdlib)
- [ ] Does not require third-party packages at runtime
- [ ] Has clear production evidence or a realistic scenario where it would
  be needed
- [ ] Has a clear state machine or decision boundary
- [ ] Uses portable paths (environment variables, not hardcoded homes)
- [ ] Has tests covering: normal operation, failure modes, edge cases

---

## Questions?

- **Technical:** Open an issue with the `question` label
- **Security:** Email security@hummbl.io (do not open public issues for
  security concerns)
- **General:** Reach out on the HUMMBL governance bus

---

**License:** Apache 2.0. By contributing, you agree that your contributions
will be licensed under the same license.
