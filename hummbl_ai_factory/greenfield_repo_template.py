"""
greenfield_repo_template.py — Create new local repos with proper greenfield rules

Usage:
  python greenfield_repo_template.py create --name hummbl-psi-integration --domain infrastructure --sensitivity Base120
  python greenfield_repo_template.py list-templates

Creates:
  - Repo directory under HUMMBL_PROJECTS_DIR (default ~/PROJECTS)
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
import subprocess
from pathlib import Path

from hummbl_ai_factory.paths import projects_root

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

> **Status**: GREENFIELD — Created {date}  
> **Domain**: {domain}  
> **Sensitivity**: {sensitivity}  
> **Scavenging Targets**: {targets}

## Description

{description}

## Greenfield Rules

1. **All code is stdlib-only** unless explicitly approved via ADR.
2. **Every PR requires a receipt** (`extraction_router.py route --source-repo {name}`).
3. **No secrets in code** — use env vars or Keychain.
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
python -m hummbl_ai_factory.extraction_router route \\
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
- **Path**: {base}/{name}
- **Domain**: {domain}
- **Sensitivity**: {sensitivity}
- **Scavenging Targets**: {targets}

## Conventions

- Python 3.11+ (match founder-mode policy)
- stdlib-only for `src/` and `services/`
- Tests in `tests/`, all must pass before push
- Documentation in `docs/`, Markdown only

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


def create_repo(name, domain, sensitivity, description=None):
    """Create a new greenfield repo with proper structure."""
    template = TEMPLATES.get(domain, TEMPLATES["experimental"])
    repo_path = projects_root() / name
    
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
    date = subprocess.run(["git", "-C", str(repo_path), "log", "--format=%cd", "--date=short", "-1"],
                         capture_output=True, text=True).stdout.strip() or "2026-06-18"
    
    readme = README_TEMPLATE.format(
        name=name, date=date, domain=domain, sensitivity=sensitivity,
        targets=targets, description=description or template["description"],
        base=str(projects_root()),
    )
    (repo_path / "README.md").write_text(readme, encoding="utf-8")
    
    agents = AGENTS_TEMPLATE.format(
        name=name, domain=domain, sensitivity=sensitivity, targets=targets,
        base=str(projects_root()),
    )
    (repo_path / "AGENTS.md").write_text(agents, encoding="utf-8")
    
    (repo_path / ".gitignore").write_text(GITIGNORE_TEMPLATE, encoding="utf-8")
    
    license_text = LICENSE_APACHE2 if sensitivity == "Base120" else LICENSE_PROPRIETARY
    (repo_path / "LICENSE").write_text(license_text, encoding="utf-8")
    
    # Initial commit
    subprocess.run(["git", "add", "."], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", f"chore: greenfield init {name}\n\nDomain: {domain}\nSensitivity: {sensitivity}\nTargets: {targets}\n"],
        cwd=repo_path,
        check=True,
        capture_output=True,
    )
    
    return {
        "name": name,
        "path": str(repo_path),
        "domain": domain,
        "sensitivity": sensitivity,
        "targets": template["scavenging_targets"],
        "files_created": ["README.md", "AGENTS.md", ".gitignore", "LICENSE"] + template["structure"],
    }


def main():
    parser = argparse.ArgumentParser(description="Greenfield Repo Template")
    subparsers = parser.add_subparsers(dest="command")
    
    create_parser = subparsers.add_parser("create", help="Create a new repo")
    create_parser.add_argument("--name", required=True)
    create_parser.add_argument("--domain", required=True, choices=list(TEMPLATES.keys()))
    create_parser.add_argument("--sensitivity", default="Base120", choices=["Base120", "Domain120", "BaseN", "Personal"])
    create_parser.add_argument("--description")
    
    list_parser = subparsers.add_parser("list-templates", help="List available templates")
    
    args = parser.parse_args()
    
    if args.command == "create":
        result = create_repo(args.name, args.domain, args.sensitivity, args.description)
        print(json.dumps(result, indent=2))
    elif args.command == "list-templates":
        for key, val in TEMPLATES.items():
            print(f"{key}: {val['description']} (default: {val['default_sensitivity']})")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
