"""
greenfield_repo_template.py — Create new local repos with proper greenfield rules

Usage:
  python greenfield_repo_template.py create --name hummbl-psi-integration --domain infrastructure --sensitivity Base120
  python greenfield_repo_template.py list-templates

Creates:
  - Repo directory under C:/Users/Owner/PROJECTS/
  - .git init
  - README.md with greenfield rules
  - AGENTS.md with machine-local conventions
  - .gitignore
  - LICENSE (Apache 2.0 for Base120, proprietary for BaseN)
  - docs/ directory
  - Initial commit

All stdlib-only. No external dependencies.
"""

import argparse
import json
import os
import re
import subprocess
from datetime import date
from pathlib import Path

try:
    from .field_profile import record_for_profile, validate_field_profile
except ImportError:  # Direct script execution.
    from field_profile import record_for_profile, validate_field_profile

GREENFIELD_BASE = "C:/Users/Owner/PROJECTS"

TEMPLATES = {
    "cognitive_governance": {
        "description": "Cognitive governance service or doctrine component",
        "default_sensitivity": "Base120",
        "scavenging_targets": ["hummbl-governance", "unified-frameworks"],
        "structure": ["src/", "tests/", "docs/", ".github/workflows/"],
    },
    "infrastructure": {
        "description": "Protocol, schema, or infrastructure component",
        "default_sensitivity": "Base120",
        "scavenging_targets": ["unified-frameworks", "hummbl-bus"],
        "structure": ["src/", "specs/", "tests/", "docs/"],
    },
    "research": {
        "description": "Research artifact, paper, or intelligence product",
        "default_sensitivity": "Base120",
        "scavenging_targets": ["hummbl-research", "hummbl-starter-kit"],
        "structure": ["papers/", "data/", "notebooks/", "docs/"],
    },
    "consumer_product": {
        "description": "Consumer-facing product component",
        "default_sensitivity": "BaseN",
        "scavenging_targets": ["ownward-app"],
        "structure": ["src/", "ui/", "tests/", "docs/", "config/"],
    },
    "agent_runtime": {
        "description": "Agent tool, skill, or runtime component",
        "default_sensitivity": "Base120",
        "scavenging_targets": [".agents", "hummbl-governance"],
        "structure": ["src/", "skills/", "tests/", "docs/"],
    },
    "experimental": {
        "description": "Experimental or prototype work",
        "default_sensitivity": "Base120",
        "scavenging_targets": ["founder-mode"],
        "structure": ["src/", "experiments/", "docs/"],
    },
}

LICENSE_APACHE2 = """Apache License
Version 2.0, January 2004
http://www.apache.org/licenses/

Copyright 2026 HUMMBL Research Institute

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""

LICENSE_PROPRIETARY = """Copyright 2026 HUMMBL Research Institute. All rights reserved.

This software and associated documentation files (the "Software") are the
proprietary and confidential information of HUMMBL Research Institute.

Unauthorized copying, distribution, modification, or use of this Software,
strictly prohibited. For licensing inquiries, contact: legal@hummbl.io
"""

README_TEMPLATE = """# {name}

> **Lifecycle**: GREEN — Created {date}
> **Domain**: {domain}  
> **Sensitivity**: {sensitivity}  
> **Field Profile**: lifecycle={lifecycle}; exposure={exposure}; hosting={hosting}; criticality={criticality}
> **Scavenging Targets**: {targets}

## Description

{description}

## Greenfield Rules

1. **All code is stdlib-only** unless explicitly approved via ADR.
2. **Every PR requires a receipt** (`extraction_router.py route --source-repo {name}`).
3. **No secrets in code** — load the process environment from the approved host secret manager; never add `.env` files.
4. **Conventional Commits** — always sign, never `--no-verify`.
5. **Branch naming**: `type/agent/short-desc`
6. **AGENTS.md exists** — machine-local conventions documented.
7. **Tests before push** — run `pytest` locally.
8. **Scavenging is the goal** — every session must extract to a target host.

## Quick Start

```bash
# Run tests
python -m pytest tests/ -v

# Route an extraction
python extraction_router.py route \\
  --source-repo {name} \\
  --primitive-type <type> \\
  --maturity alpha \\
  --sensitivity {sensitivity}
```

## Ledger

```
{name}: v0.1.0-greenfield | created: {date} | domain: {domain} | 
sensitivity: {sensitivity} | targets: {targets} | 
next: first_extraction → receipt → route → target_host
```
"""

AGENTS_TEMPLATE = """# AGENTS.md — {name}

> **Repo-specific agent guidance for {name}**
> Machine-global AGENTS.md wins on conflict for machine-level policy.

## Repo Identity

- **Name**: {name}
- **Path**: C:/Users/Owner/PROJECTS/{name}
- **Domain**: {domain}
- **Sensitivity**: {sensitivity}
- **Field Profile**: lifecycle={lifecycle}; exposure={exposure}; hosting={hosting}; criticality={criticality}
- **Scavenging Targets**: {targets}

## Conventions

- Python 3.11+ (match founder-mode policy)
- stdlib-only for `src/` and `services/`
- Tests in `tests/`, all must pass before push
- Documentation in `docs/`, Markdown only

## Session Admission

1. Read `.hummbl-field-profile.json` and enforce every coordinate.
2. Read this file plus any constitution or contract before changing state.
3. Treat `legacy_projection` as display-only; it never grants authority.

## Off-Limits

- No consumer app code (goes to ownward-app)
- no personal data
- No external API keys committed
- No `rm -rf` on broad paths

## Extraction Protocol

1. Identify primitive type
2. Run `extraction_router.py route`
3. Generate receipt with evidence_hash
4. Commit with receipt reference
5. Push to appropriate target host
"""

GITIGNORE_TEMPLATE = """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.venv/
venv/
.env

# IDEs
.vscode/
.idea/
*.swp

# OS
.DS_Store
Thumbs.db

# Secrets
credentials.json
*.key
*.pem

# Local state
_state/
_tmp/
.cache/

# Build
dist/
build/
*.egg-info/
"""


def create_repo(
    name,
    domain,
    sensitivity,
    description=None,
    field_profile=None,
    cohort_id=None,
):
    """Create a new repo after profile validation and the optional cohort gate."""
    profile_errors = validate_field_profile(field_profile)
    if profile_errors:
        return {"error": "Invalid or missing field profile", "details": profile_errors}
    if field_profile["lifecycle"] != "green":
        return {"error": "Greenfield template requires lifecycle:green"}
    if field_profile["exposure"] == "black":
        return {"error": "Greenfield template cannot create exposure:black surfaces"}
    if field_profile["exposure"] == "white" and sensitivity != "Base120":
        return {"error": "exposure:white requires Base120 sensitivity"}
    if domain not in TEMPLATES:
        return {"error": f"Unknown template domain: {domain}"}
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        return {"error": "Repository name must be a lowercase hyphenated slug"}
    if cohort_id:
        return {
            "error": "Cohort launch is not authorized",
            "cohort_id": cohort_id,
            "gate": "template_locked_pending_separate_operator_launch_decision",
        }
    template = TEMPLATES[domain]
    repo_path = Path(GREENFIELD_BASE) / name
    
    if repo_path.exists():
        return {"error": f"Repo already exists: {repo_path}"}
    
    # Create directories
    repo_path.mkdir(parents=True)
    for subdir in template["structure"]:
        (repo_path / subdir).mkdir(parents=True, exist_ok=True)
    
    # Initialize git
    subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    
    # Write files
    targets = ", ".join(template["scavenging_targets"])
    created_date = date.today().isoformat()
    
    readme = README_TEMPLATE.format(
        name=name, date=created_date, domain=domain, sensitivity=sensitivity,
        targets=targets, description=description or template["description"],
        **field_profile,
    )
    (repo_path / "README.md").write_text(readme, encoding="utf-8")
    
    agents = AGENTS_TEMPLATE.format(
        name=name, domain=domain, sensitivity=sensitivity, targets=targets,
        **field_profile,
    )
    (repo_path / "AGENTS.md").write_text(agents, encoding="utf-8")
    
    (repo_path / ".gitignore").write_text(GITIGNORE_TEMPLATE, encoding="utf-8")
    (repo_path / ".hummbl-field-profile.json").write_text(
        json.dumps(record_for_profile(field_profile), indent=2) + "\n", encoding="utf-8"
    )
    
    license_text = LICENSE_APACHE2 if sensitivity == "Base120" else LICENSE_PROPRIETARY
    (repo_path / "LICENSE").write_text(license_text, encoding="utf-8")
    
    # Initial commit
    subprocess.run(["git", "add", "."], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-S", "-m", f"chore: greenfield init {name}\n\nDomain: {domain}\nSensitivity: {sensitivity}\nTargets: {targets}\nField-Profile: hummbl.field-profile.v2"],
                   cwd=repo_path, check=True, capture_output=True)
    
    return {
        "name": name,
        "path": str(repo_path),
        "domain": domain,
        "sensitivity": sensitivity,
        "field_profile": field_profile,
        "cohort_id": cohort_id,
        "targets": template["scavenging_targets"],
        "files_created": ["README.md", "AGENTS.md", ".gitignore", ".hummbl-field-profile.json", "LICENSE"] + template["structure"],
    }


def main():
    parser = argparse.ArgumentParser(description="Greenfield Repo Template")
    subparsers = parser.add_subparsers(dest="command")
    
    create_parser = subparsers.add_parser("create", help="Create a new repo")
    create_parser.add_argument("--name", required=True)
    create_parser.add_argument("--domain", required=True, choices=list(TEMPLATES.keys()))
    create_parser.add_argument("--sensitivity", default="Base120", choices=["Base120", "Domain120", "BaseN", "Personal"])
    create_parser.add_argument("--description")
    create_parser.add_argument("--lifecycle", required=True, choices=["green"])
    create_parser.add_argument("--exposure", required=True, choices=["internal", "white"])
    create_parser.add_argument("--hosting", required=True, choices=["local", "blue", "hybrid"])
    create_parser.add_argument("--criticality", required=True, choices=["standard", "red"])
    create_parser.add_argument("--cohort-id")
    
    list_parser = subparsers.add_parser("list-templates", help="List available templates")
    
    args = parser.parse_args()
    
    if args.command == "create":
        result = create_repo(
            args.name,
            args.domain,
            args.sensitivity,
            args.description,
            field_profile={
                "lifecycle": args.lifecycle,
                "exposure": args.exposure,
                "hosting": args.hosting,
                "criticality": args.criticality,
            },
            cohort_id=args.cohort_id,
        )
        print(json.dumps(result, indent=2))
    elif args.command == "list-templates":
        for key, val in TEMPLATES.items():
            print(f"{key}: {val['description']} (default: {val['default_sensitivity']})")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
