# hummbl-ai-factory

AI Factory simulation queue, scheduler, worker, and field-profile routing — stdlib-only Python 3.11+.

## Overview

Recovered service modules plus the field-profile v2 compatibility layer:

| Module | Description |
|--------|-------------|
| `ai_factory_queue.py` | Job queue with dataclasses, JSON persistence, schema validation |
| `ai_factory_scheduler.py` | File-backed scheduler with admission/closeout API |
| `ai_factory_worker.py` | Worker process with threading and heartbeat |
| `ai_factory_executors.py` | Executor protocol pattern and artifact stub executor |
| `extraction_router.py` | Field-profile extraction router with CLI |
| `free_intelligence_router.py` | Free-tier model router |
| `field_profile.py` | Field-profile v2 validation, precedence, projection, and legacy translation |
| `nexus_field_classifier.py` | Per-coordinate field-profile classification with redacted off-limits handling |
| `greenfield_repo_template.py` | Profile-required repository template and cohort gate |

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

# Classify a repo's field profile
python hummbl_ai_factory/nexus_field_classifier.py classify --path /path/to/repo

# Generate a repository from an explicit field profile
python hummbl_ai_factory/greenfield_repo_template.py create --name my-project \
  --domain experimental --sensitivity Base120 --lifecycle green \
  --exposure internal --hosting local --criticality standard
```

## Testing

```bash
pytest hummbl_ai_factory/tests/ -v
```

The field-profile contract, classifier, router, and template gates are covered by the package test suite.

## License

Apache 2.0
