"""
nexus_field_classifier.py — Auto-detect field type from repo metadata.

Canonical field classification per FIELD_TAXONOMY_DOCTRINE_2026-06-18.md.
Scan repo metadata and classify into one of 8 fields:
  greenfield, brownfield, yellowfield, redfield, blackfield, whitefield, bluefield, greyfield

Usage:
  python -m hummbl_ai_factory classify classify --path path/to/repo
  python -m hummbl_ai_factory classify batch --base-path $HUMMBL_PROJECTS_DIR --output classification.json

All stdlib-only. No external dependencies.
"""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

from hummbl_ai_factory.paths import projects_root


# =============================================================================
# CANONICAL FIELD DEFINITIONS
# =============================================================================

FIELDS = {
    "greenfield": {
        "description": "New repo, no legacy, stdlib-only, fleet-native rules",
        "scavenging_from": True,
        "scavenging_to": True,
        "necrosis_deletion": "P2-INDEPENDENT",
    },
    "brownfield": {
        "description": "Legacy code, external deps, technical debt, gradual migration",
        "scavenging_from": "primitives_only",
        "scavenging_to": "greenfield_successor",
        "necrosis_deletion": "P0-SAFETY-CRITICAL",
    },
    "yellowfield": {
        "description": "Deprecated, read-only, tombstoned, terminal",
        "scavenging_from": False,
        "scavenging_to": False,
        "necrosis_deletion": "P2-INDEPENDENT",
    },
    "redfield": {
        "description": "Safety-critical, operator-only, formal verification, never deleted",
        "scavenging_from": "patterns_only",
        "scavenging_to": False,
        "necrosis_deletion": "FORBIDDEN",
    },
    "blackfield": {
        "description": "Personal, off-limits, absolute privacy",
        "scavenging_from": False,
        "scavenging_to": False,
        "necrosis_deletion": "operator_only",
    },
    "whitefield": {
        "description": "Open-source, public, transparent, external PRs welcome",
        "scavenging_from": True,
        "scavenging_to": "N/A (is target)",
        "necrosis_deletion": "public_archive_first",
    },
    "bluefield": {
        "description": "Cloud-native, external, metered, egress-guarded",
        "scavenging_from": "patterns_only",
        "scavenging_to": "greenfield",
        "necrosis_deletion": "P1 (affects operations)",
    },
    "greyfield": {
        "description": "Hybrid, greenfield + brownfield zones, in transition",
        "scavenging_from": "greenfield_zone_only",
        "scavenging_to": "greenfield_zone_to_any",
        "necrosis_deletion": "zone_dependent",
    },
}


# Blackfield names are used only as a pre-scan denylist. Matches must not be
# recursed, git-inspected, or reported with exact names/paths.
BLACKFIELD_NAME_PATTERNS = [
    r"job-search",
    r"meeting-archive",
    r"open-brain-plan",
    r"phase0b-mike",
    r"randy",
    r"OBLITERATUS",
    r"ST3GG",
    r"swarm-test",
    r"Whether",
    r"whether-book",
    r"krineia",
    r"nsca",
    r"reubenbowlby-site",
    r"coaching",
    r"nonhummbl",
    r"family",
    r"friends",
    r"jenna",
    r"mike",
    r"dan",
    r"zac",
    r"trei",
    r"travis",
    r"thea",
    r"tabbatha",
    r"chris",
    r"carina",
    r"edward",
]

PLATFORM_NAMES = {
    "founder-mode",
    "mission-mode",
    "hummbl-production",
    "foundermode-app",
    "ownward-app",
    "kernel",
}

PLATFORM_CANDIDATE_NAMES = {
    "hummbl-agent",
    "hummbl-gaas",
    "hummbl-mesh",
    "hummbl-telemetry",
    "autoresearch-pipeline",
    "arcana",
    "PSI",
    "model-eval",
    "hummbl-media",
    "hummbl-live",
    "scavenger-mode",
}

LANE_ARTIFACT_PATTERNS = [
    r"_review",
    r"_review_clones",
    r"_worktrees",
    r"worktrees",
    r".*-audit$",
    r".*-backlog$",
    r".*-split-patches$",
    r".*-canary$",
    r".*-mirror$",
    r".*-quality-audit$",
]


def _matches_any(patterns, value):
    return any(re.search(pattern, value, re.IGNORECASE) for pattern in patterns)


def is_blackfield_name(repo_path):
    """Return True when a repo path name is in the blackfield denylist."""
    return _matches_any(BLACKFIELD_NAME_PATTERNS, Path(repo_path).name)


def surface_kind_for_name(repo_path):
    """Classify platform boundary separately from lifecycle field."""
    name = Path(repo_path).name
    if is_blackfield_name(repo_path):
        return "blackfield"
    if name in PLATFORM_NAMES:
        return "platform"
    if name in PLATFORM_CANDIDATE_NAMES:
        return "platform_candidate"
    if _matches_any(LANE_ARTIFACT_PATTERNS, name):
        return "lane_artifact"
    return "primitive_or_repo"


def redacted_blackfield_result():
    return {
        "field": "blackfield",
        "surface_kind": "blackfield",
        "confidence": 1.0,
        "rationale": ["Blackfield denylist match; content not scanned"],
        "scores": {"blackfield": 100},
        "name": "[redacted-blackfield]",
        "path": "[redacted]",
        "remote": None,
    }

# =============================================================================
# HEURISTICS — Ordered by priority (highest first)
# =============================================================================

def heuristic_blackfield(repo_path, files, readme_content, remote):
    """Check for personal/off-limits markers."""
    score = 0
    signals = []

    # Explicit blackfield marker
    if "BLACKFIELD.md" in files:
        score += 100
        signals.append("BLACKFIELD.md present")

    # Personal/off-limits names are denylist matches only. Do not disclose names.
    if is_blackfield_name(repo_path):
        score += 80
        signals.append("Blackfield denylist match")

    # Non-HUMMBL remote (personal GitHub, etc.)
    if remote and "reubenbowlby" in remote.lower():
        score += 60
        signals.append("Personal remote (reubenbowlby)")

    # No HUMMBL or hummbl-dev in remote
    if remote and "hummbl" not in remote.lower() and "hummbl-dev" not in remote.lower():
        score += 30
        signals.append("Non-HUMMBL remote")

    return score, signals


def heuristic_redfield(repo_path, files, readme_content, remote):
    """Check for safety-critical markers."""
    score = 0
    signals = []

    # Explicit safety markers
    safety_files = ["SAFETY_INVARIANTS.md", "SAFETY_CRITICAL", "kill_switch", "circuit_breaker"]
    for sf in safety_files:
        if sf.lower() in [f.lower() for f in files]:
            score += 100
            signals.append(f"Safety file: {sf}")

    # Safety terms in README
    safety_terms = ["safety-critical", "kill switch", "thermal guard", "circuit breaker",
                     "formal verification", "operator-only", "never fail"]
    if readme_content:
        for term in safety_terms:
            if term.lower() in readme_content.lower():
                score += 50
                signals.append(f"Safety term in README: {term}")
                break

    # Specific redfield service names
    redfield_names = [
        r"kill_switch", r"thermal_guard", r"auto_halt", r"circuit_breaker",
        r"emergency_override", r"hardware_guard", r"dead_mans_switch",
        r"guardrail_crosscheck", r"bus-global", r"gitea_ci_health",
    ]
    name_lower = Path(repo_path).name.lower()
    for pattern in redfield_names:
        if re.search(pattern, name_lower):
            score += 90
            signals.append(f"Redfield name pattern: {pattern}")
            break

    return score, signals


def heuristic_yellowfield(repo_path, files, readme_content, remote):
    """Check for deprecated/archived markers."""
    score = 0
    signals = []

    # Explicit deprecated markers
    if "DEPRECATED" in files or "DEPRECATED.md" in files:
        score += 100
        signals.append("DEPRECATED.md present")

    # Archive in name
    name_lower = Path(repo_path).name.lower()
    if "archive" in name_lower or "archived" in name_lower or "superseded" in name_lower:
        score += 100
        signals.append("Archive/superseded in name")

    # Deprecated in README
    if readme_content and ("deprecated" in readme_content.lower() or
                           "do not use" in readme_content.lower() or
                           "superseded by" in readme_content.lower()):
        score += 80
        signals.append("Deprecated in README")

    # Empty repo (no files beyond git)
    non_git_files = [f for f in files if not f.startswith(".")]
    if len(non_git_files) <= 2:
        score += 60
        signals.append("Nearly empty repo")

    return score, signals


def heuristic_whitefield(repo_path, files, readme_content, remote):
    """Check for open-source/public markers."""
    score = 0
    signals = []

    # Public GitHub remote
    if remote and "github.com" in remote.lower():
        # hummbl-dev org = whitefield
        if "hummbl-dev" in remote.lower():
            score += 70
            signals.append("Public GitHub remote (hummbl-dev)")
        else:
            # Other GitHub = likely whitefield or external
            score += 40
            signals.append("Public GitHub remote")

    # Open-source license
    license_file = None
    for f in files:
        if f.upper().startswith("LICENSE"):
            license_file = f
            break
    if license_file:
        license_path = Path(repo_path) / license_file
        if license_path.exists():
            content = license_path.read_text(errors="ignore").lower()
            if "apache" in content or "mit" in content or "bsd" in content:
                score += 50
                signals.append("Open-source license (Apache/MIT/BSD)")

    # CODE_OF_CONDUCT.md
    if "CODE_OF_CONDUCT.md" in files:
        score += 40
        signals.append("CODE_OF_CONDUCT.md present")

    # CONTRIBUTING.md
    if "CONTRIBUTING.md" in files:
        score += 30
        signals.append("CONTRIBUTING.md present")

    return score, signals


def heuristic_bluefield(repo_path, files, readme_content, remote):
    """Check for cloud/external service markers."""
    score = 0
    signals = []

    # Cloud-specific files
    cloud_files = ["terraform", "pulumi", "cloudformation", ".github/workflows", "dockerfile",
                   "kubernetes", "helm", "serverless.yml", "vercel.json", "netlify.toml"]
    for cf in cloud_files:
        if any(cf.lower() in f.lower() for f in files):
            score += 40
            signals.append(f"Cloud file: {cf}")
            break

    # API/service descriptors
    if any(f.endswith(".yaml") and "openapi" in f.lower() for f in files):
        score += 30
        signals.append("OpenAPI spec present")

    # SaaS integration markers
    saas_terms = ["aws", "azure", "gcp", "cloudflare", "tailwind", "stripe", "twilio"]
    if readme_content:
        for term in saas_terms:
            if term in readme_content.lower():
                score += 30
                signals.append(f"SaaS term in README: {term}")
                break

    return score, signals


def heuristic_greyfield(repo_path, files, readme_content, remote):
    """Check for hybrid/transition markers."""
    score = 0
    signals = []

    # Explicit greyfield marker
    if "GREYFIELD_TRANSITION.md" in files:
        score += 100
        signals.append("GREYFIELD_TRANSITION.md present")

    # TECHNICAL_DEBT.md + greenfield rules simultaneously
    has_debt = "TECHNICAL_DEBT.md" in files
    has_greenfield = any(f == "AGENTS.md" for f in files) and any(f.startswith("src/") for f in files)
    if has_debt and has_greenfield:
        score += 80
        signals.append("Both debt and greenfield structure present")

    # Multiple version directories
    version_dirs = [d for d in files if re.match(r"v\d+|version|legacy|old", d, re.I)]
    if len(version_dirs) >= 2:
        score += 40
        signals.append("Multiple version/legacy directories")

    return score, signals


def heuristic_brownfield(repo_path, files, readme_content, remote):
    """Check for legacy/debt markers."""
    score = 0
    signals = []

    # Explicit debt marker
    if "TECHNICAL_DEBT.md" in files:
        score += 100
        signals.append("TECHNICAL_DEBT.md present")

    # External dependencies
    dep_files = ["requirements.txt", "package.json", "Cargo.toml", "Gemfile", "go.mod",
                 "pom.xml", "build.gradle", "setup.py", "pyproject.toml"]
    has_deps = False
    for df in dep_files:
        if df in files:
            dep_path = Path(repo_path) / df
            if dep_path.exists():
                content = dep_path.read_text(errors="ignore")
                # Count dependency lines (rough heuristic)
                dep_count = len([l for l in content.splitlines() if l.strip() and not l.strip().startswith("#")])
                if dep_count > 5:
                    score += 40
                    signals.append(f"External deps in {df} ({dep_count} lines)")
                    has_deps = True
                    break

    # Legacy naming
    legacy_patterns = [r"legacy", r"old_", r"deprecated", r"v1_", r"original"]
    name_lower = Path(repo_path).name.lower()
    for pattern in legacy_patterns:
        if re.search(pattern, name_lower):
            score += 30
            signals.append(f"Legacy name pattern: {pattern}")
            break

    # Fork indicator
    if remote:
        # Forks of external repos
        non_hummbl_remotes = ["microsoft", "nvidia", "google", "facebook", "apache"]
        for org in non_hummbl_remotes:
            if org in remote.lower():
                score += 80
                signals.append(f"External fork: {org}")
                break

    # No AGENTS.md (pre-fleet repo)
    if "AGENTS.md" not in files:
        score += 30
        signals.append("No AGENTS.md (pre-fleet)")

    return score, signals


def heuristic_greenfield(repo_path, files, readme_content, remote):
    """Check for new-repo markers."""
    score = 0
    signals = []

    # Greenfield marker in README
    if readme_content and "greenfield" in readme_content.lower():
        score += 80
        signals.append("Greenfield mentioned in README")

    # AGENTS.md present
    if "AGENTS.md" in files:
        score += 40
        signals.append("AGENTS.md present")

    # Modern structure
    modern_structure = ["src/", "tests/", "docs/", ".gitignore"]
    for ms in modern_structure:
        if any(f.startswith(ms.rstrip("/")) for f in files):
            score += 15

    if score > 0:
        signals.append("Modern repo structure")

    # No external deps (stdlib-only indicator)
    dep_files = ["requirements.txt", "setup.py"]
    has_ext_deps = False
    for df in dep_files:
        if df in files:
            dep_path = Path(repo_path) / df
            if dep_path.exists():
                content = dep_path.read_text(errors="ignore")
                if len(content.splitlines()) > 3:
                    has_ext_deps = True
                    break

    if not has_ext_deps:
        score += 20
        signals.append("No external deps (stdlib-only likely)")

    return score, signals


# =============================================================================
# CLASSIFICATION ENGINE
# =============================================================================

HEURISTICS = [
    ("blackfield", heuristic_blackfield, 90),    # Personal privacy first
    ("redfield", heuristic_redfield, 85),       # Safety second
    ("yellowfield", heuristic_yellowfield, 80),  # Dead third
    ("whitefield", heuristic_whitefield, 50),   # Public
    ("bluefield", heuristic_bluefield, 40),      # Cloud
    ("greyfield", heuristic_greyfield, 60),      # Hybrid
    ("brownfield", heuristic_brownfield, 50),    # Legacy
    ("greenfield", heuristic_greenfield, 30),   # New (lowest priority — default)
]


def classify_repo(repo_path):
    """
    Classify a single repo.
    Returns: {
        "field": str,
        "confidence": float (0-1),
        "rationale": [str],
        "scores": {field: score},
    }
    """
    path = Path(repo_path)
    if not path.exists():
        return {"field": "unknown", "confidence": 0.0, "rationale": ["Path does not exist"], "scores": {}}

    if is_blackfield_name(path):
        return redacted_blackfield_result()

    # Gather metadata
    files = []
    try:
        for item in path.rglob("*"):
            if item.is_file():
                try:
                    rel = str(item.relative_to(path))
                except (ValueError, OSError):
                    continue
                if not rel.startswith(".") or rel.count(".") <= 1:
                    files.append(rel)
    except (PermissionError, OSError):
        pass

    # README content
    readme_content = ""
    for readme_name in ["README.md", "readme.md", "README.rst"]:
        readme_path = path / readme_name
        if readme_path.exists():
            try:
                readme_content = readme_path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                pass
            break

    # Git remote
    remote = None
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "remote", "get-url", "origin"],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            remote = result.stdout.strip()
    except Exception:
        pass

    # Run all heuristics
    scores = {}
    all_signals = {}
    for field_name, heuristic, _ in HEURISTICS:
        score, signals = heuristic(str(path), files, readme_content, remote)
        scores[field_name] = score
        all_signals[field_name] = signals

    # Determine winner
    if not scores:
        return {"field": "unknown", "confidence": 0.0, "rationale": ["No scores computed"], "scores": {}}

    max_score = max(scores.values())
    if max_score == 0:
        # Default: greyfield for mixed, greenfield for new-looking
        try:
            has_agents = "AGENTS.md" in [f.name for f in path.iterdir()]
        except (PermissionError, OSError):
            has_agents = False
        if has_agents:
            return {
                "field": "greenfield",
                "confidence": 0.3,
                "rationale": ["Default classification: new repo with AGENTS.md"],
                "scores": scores,
            }
        return {
            "field": "greyfield",
            "confidence": 0.2,
            "rationale": ["Default classification: indeterminate, likely hybrid"],
            "scores": scores,
        }

    # Find all fields with max score
    winners = [f for f, s in scores.items() if s == max_score]
    winner = winners[0]

    # Confidence: normalize against sum of all scores
    total = sum(scores.values())
    confidence = max_score / total if total > 0 else 0.0

    # Build rationale from winner's signals + runner-up context
    rationale = all_signals.get(winner, [])
    if len(winners) > 1:
        rationale.append(f"Tie detected with: {', '.join(winners[1:])}")

    # Add context if another field is close
    for field, score in scores.items():
        if field != winner and score > max_score * 0.7:
            rationale.append(f"Close runner-up: {field} (score: {score})")

    return {
        "field": winner,
        "surface_kind": surface_kind_for_name(path),
        "confidence": round(confidence, 3),
        "rationale": rationale,
        "scores": scores,
        "name": path.name,
        "path": str(path),
        "remote": remote,
    }


def batch_classify(base_path, output_file=None):
    """Classify all repos under a base directory."""
    base = Path(base_path)
    if not base.exists():
        return {"error": f"Base path not found: {base_path}"}

    results = []
    errors = []

    for item in base.iterdir():
        if not item.is_dir():
            continue
        if is_blackfield_name(item):
            results.append(redacted_blackfield_result())
            continue
        git_dir = item / ".git"
        if not git_dir.exists():
            continue

        try:
            classification = classify_repo(str(item))
            results.append(classification)
        except Exception as e:
            errors.append({"name": item.name, "error": str(e)})

    # Sort by field then name
    results.sort(key=lambda x: (x["field"], x.get("name", "")))

    summary = {}
    for r in results:
        field = r["field"]
        summary[field] = summary.get(field, 0) + 1

    output = {
        "base_path": str(base),
        "total_scanned": len(results) + len(errors),
        "classified": len(results),
        "errors": len(errors),
        "summary": summary,
        "results": results,
        "error_details": errors,
    }

    if output_file:
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2)

    return output


def generate_report(classification_file):
    """Generate a human-readable report from classification JSON."""
    with open(classification_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    lines = []
    lines.append("=" * 70)
    lines.append("NEXUS FIELD CLASSIFICATION REPORT")
    lines.append(f"Base Path: {data['base_path']}")
    lines.append(f"Generated: {__import__('time').strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 70)
    lines.append("")

    # Summary
    lines.append("SUMMARY")
    lines.append("-" * 40)
    for field, count in sorted(data["summary"].items(), key=lambda x: -x[1]):
        lines.append(f"  {field:12s}: {count:3d} repos")
    lines.append(f"  {'errors':12s}: {data['errors']:3d} repos")
    lines.append("")

    # Per-field detail
    for field in sorted(data["summary"].keys()):
        lines.append(f"\n{'='*70}")
        lines.append(f"FIELD: {field.upper()}")
        lines.append(f"{'='*70}")

        field_repos = [r for r in data["results"] if r["field"] == field]
        for repo in field_repos:
            lines.append(f"\n  {repo.get('name', 'unknown')}")
            lines.append(f"    Path: {repo.get('path', 'N/A')}")
            lines.append(f"    Confidence: {repo.get('confidence', 0)}")
            lines.append(f"    Remote: {repo.get('remote', 'N/A')}")
            if repo.get("rationale"):
                lines.append(f"    Rationale:")
                for r in repo["rationale"]:
                    lines.append(f"      - {r}")

    return "\n".join(lines)


# =============================================================================
# CLI
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Nexus Field Classifier")
    subparsers = parser.add_subparsers(dest="command")

    classify_parser = subparsers.add_parser("classify", help="Classify a single repo")
    classify_parser.add_argument("--path", required=True)

    batch_parser = subparsers.add_parser("batch", help="Classify all repos under a path")
    batch_parser.add_argument("--base-path", default=None, help="Defaults to HUMMBL_PROJECTS_DIR or ~/PROJECTS")
    batch_parser.add_argument("--output", default="field_classification.json")

    report_parser = subparsers.add_parser("report", help="Generate report from classification")
    report_parser.add_argument("--classification", required=True)
    report_parser.add_argument("--output", default="field_report.txt")

    args = parser.parse_args()

    if args.command == "classify":
        result = classify_repo(args.path)
        print(json.dumps(result, indent=2))

    elif args.command == "batch":
        result = batch_classify(args.base_path or str(projects_root()), args.output)
        print(json.dumps({k: v for k, v in result.items() if k != "results"}, indent=2))
        print(f"\nDetailed results written to: {args.output}")

    elif args.command == "report":
        report = generate_report(args.classification)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"Report written to: {args.output}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
