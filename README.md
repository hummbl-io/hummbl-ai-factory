# hummbl-ai-factory

AI Factory simulation queue, scheduler, worker, and field routing — stdlib-only Python 3.11+.

## Overview

Eight service modules recovered from the archived `founder-mode` repository:

| Module | Lines | Description |
|--------|-------|-------------|
| `ai_factory_queue.py` | 415 | Job queue with dataclasses, JSON persistence, schema validation |
| `ai_factory_scheduler.py` | 318 | File-backed scheduler with admission/closeout API |
| `ai_factory_worker.py` | 282 | Worker process with threading and heartbeat |
| `ai_factory_executors.py` | 219 | Executor protocol pattern and artifact stub executor |
| `extraction_router.py` | 606 | Field extraction router with CLI |
| `free_intelligence_router.py` | 1597 | Free-tier model router (largest module) |
| `nexus_field_classifier.py` | 626 | Field classification for nexus (greenfield/brownfield/bluefield/blackfield) |
| `greenfield_repo_template.py` | 243 | Repo template generator |

## Provenance

Recovered from `founder-mode` branch `feat/devin/pre-commit-tailnet-uvlock-guards` (commit `c7c66068`) on 2026-08-18.

## Installation

```bash
pip install -e ".[test]"
```

## Usage

```bash
# Route an extraction
python hummbl_ai_factory/extraction_router.py route \
  --source-repo my-repo \
  --primitive-type cognitive_governance_service \
  --maturity beta

# Classify a repo's field
python hummbl_ai_factory/nexus_field_classifier.py classify --path /path/to/repo

# Generate a greenfield repo template
python hummbl_ai_factory/greenfield_repo_template.py generate --name my-project
```

## Testing

```bash
pytest hummbl_ai_factory/tests/ -v
```

4 of 8 service files have test files. 6 of 8 have inline `__main__` self-test blocks.

## License

Apache 2.0
