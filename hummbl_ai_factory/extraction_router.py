"""
extraction_router.py — Multi-Target Scavenging Router

Canonical routing service for the Scavenger-Host Doctrine.
Determines where extracted primitives should be scavenge-routed based on:
  - primitive_type (what is being extracted)
  - sensitivity_tier (Base120 / Domain120 / BaseN / Personal)
  - maturity (alpha / beta / stable / deprecated)
  - source_repo (where it came from)
  - target_host (where it should go)

Usage:
  python extraction_router.py route --source-repo founder-mode --primitive-type cognitive_governance_service --maturity beta --files src/primitives/governance.py
  python extraction_router.py validate --receipt receipts/extraction_001.json
  python extraction_router.py scan --path C:/Users/Owner/PROJECTS/ --output inventory.json

All stdlib-only. No external dependencies.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

try:
    from .field_profile import (
        SCHEMA_VERSION,
        active_constraints,
        profile_from_legacy,
        project_legacy_field,
        validate_field_profile,
    )
except ImportError:  # Direct script execution.
    from field_profile import (
        SCHEMA_VERSION,
        active_constraints,
        profile_from_legacy,
        project_legacy_field,
        validate_field_profile,
    )

# Optional: auto-classify when available.
try:
    from .nexus_field_classifier import classify_repo as _classify_repo
    _HAS_CLASSIFIER = True
except ImportError:
    try:
        from nexus_field_classifier import classify_repo as _classify_repo
        _HAS_CLASSIFIER = True
    except ImportError:
        _HAS_CLASSIFIER = False


# =============================================================================
# CONFIGURATION — Canonical scavenging targets
# =============================================================================

CANONICAL_HOSTS = {
    "hummbl-governance": {
        "path": "C:/Users/Owner/PROJECTS/hummbl-governance",
        "remote": "https://anvil.tail0ff7b3.ts.net/HUMMBL/hummbl-governance.git",
        "surface": "PyPI package + Gitea source",
        "weight": 0.30,
        "lambda_threshold": 0.8,
        "sensitivity_allowed": ["Base120", "Domain120"],
    },
    "founder-mode": {
        "path": "C:/Users/Owner/PROJECTS/founder-mode",
        "remote": "https://anvil.tail0ff7b3.ts.net/HUMMBL/founder-mode.git",
        "surface": "Internal fleet doctrine + docs",
        "weight": 0.15,
        "lambda_threshold": 0.6,
        "sensitivity_allowed": ["Base120", "Domain120", "BaseN"],
    },
    "ownward-app": {
        "path": "C:/Users/Owner/PROJECTS/ownward-app",
        "remote": "https://anvil.tail0ff7b3.ts.net/Ownward/ownward-app.git",
        "surface": "Consumer voice app",
        "weight": 0.25,
        "lambda_threshold": 0.5,
        "sensitivity_allowed": ["Base120"],  # BaseN only with operator ship
    },
    "hummbl-starter-kit": {
        "path": "C:/Users/Owner/PROJECTS/hummbl-starter-kit",
        "remote": "https://anvil.tail0ff7b3.ts.net/HUMMBL/hummbl-starter-kit.git",
        "surface": "Onboarding templates + methodology cards",
        "weight": 0.05,
        "lambda_threshold": 0.5,
        "sensitivity_allowed": ["Base120"],
    },
    "unified-frameworks": {
        "path": "C:/Users/Owner/PROJECTS/unified-frameworks",
        "remote": "https://github.com/hummbl-dev/unified-frameworks.git",
        "surface": "Corpus schemas + packet formats + protocols",
        "weight": 0.20,
        "lambda_threshold": 0.7,
        "sensitivity_allowed": ["Base120"],
    },
    "hummbl-kernel-factory": {
        "path": "C:/Users/Owner/PROJECTS/hummbl-kernel-factory",
        "remote": "https://github.com/hummbl-dev/hummbl-kernel-factory.git",
        "surface": "Meta-kernel generator templates",
        "weight": 0.10,
        "lambda_threshold": 0.5,
        "sensitivity_allowed": ["Base120"],
    },
    "hummbl-bus": {
        "path": "C:/Users/Owner/PROJECTS/hummbl-bus",
        "remote": "https://anvil.tail0ff7b3.ts.net/HUMMBL/hummbl-bus.git",
        "surface": "Bus protocol spec + bridge implementations",
        "weight": 0.10,
        "lambda_threshold": 0.5,
        "sensitivity_allowed": ["Base120"],
    },
    "hummbl-research": {
        "path": "C:/Users/Owner/PROJECTS/hummbl-research",
        "remote": "https://github.com/hummbl-dev/hummbl-research.git",
        "surface": "Academic papers + publications",
        "weight": 0.05,
        "lambda_threshold": 0.5,
        "sensitivity_allowed": ["Base120"],
    },
    ".agents": {
        "path": "C:/Users/Owner/.agents",
        "remote": None,
        "surface": "Machine-local skills + guardrails + configs",
        "weight": 0.05,
        "lambda_threshold": 0.5,
        "sensitivity_allowed": ["Base120", "Domain120"],
    },
    "anvil-ci": {
        "path": "C:/Users/Owner/PROJECTS/founder-mode/.github/workflows",
        "remote": None,
        "surface": "CI workflows + integration tests",
        "weight": 0.05,
        "lambda_threshold": 0.5,
        "sensitivity_allowed": ["Base120"],
    },
}

# Weights sum to 1.30; normalize in λ calculation

SURFACE_KIND_CONFIG = {
    "platform": {
        "notes": "Owns workflows, state, routing, integrations, and an operating surface.",
        "constraint": "Do not extract whole-platform behavior as a primitive.",
    },
    "platform_candidate": {
        "notes": "May become a platform if it gains users, durable state, ownership, and release cadence.",
        "constraint": "Route primitives out without letting the candidate absorb their source of truth.",
    },
    "primitive": {
        "notes": "Portable mechanism; may be reused by multiple platforms.",
        "constraint": "Keep small, importable, auditable, and platform-neutral.",
    },
    "lane_artifact": {
        "notes": "Branch-lane clone, patch repo, audit repo, mirror, canary, or worktree artifact.",
        "constraint": "Do not promote to platform without explicit operator promotion.",
    },
    "operational_surface": {
        "notes": "Repository or operating surface without a more specific structural kind.",
        "constraint": "Apply repository-local governance and declared profile controls.",
    },
    "primitive_or_repo": {
        "notes": "No explicit platform classification supplied.",
        "constraint": "Treat as primitive unless operator/platform taxonomy says otherwise.",
    },
}

# =============================================================================
# ROUTING RULES
# =============================================================================

ROUTING_RULES = [
    # (primitive_type, maturity_min, sensitivity_allowed, target_hosts, requires_ship_receipt)
    {"primitive_type": "cognitive_governance_service", "maturity_min": "beta", "targets": ["hummbl-governance", "unified-frameworks"], "ship_required": False},
    {"primitive_type": "fleet_doctrine", "maturity_min": "alpha", "targets": ["founder-mode"], "ship_required": False},
    {"primitive_type": "ttx_wargame", "maturity_min": "alpha", "targets": ["founder-mode"], "ship_required": False},
    {"primitive_type": "consumer_ui_component", "maturity_min": "beta", "targets": ["ownward-app"], "ship_required": False},
    {"primitive_type": "voice_model", "maturity_min": "beta", "targets": ["ownward-app"], "ship_required": False},
    {"primitive_type": "onboarding_template", "maturity_min": "stable", "targets": ["hummbl-starter-kit"], "ship_required": False},
    {"primitive_type": "methodology_card", "maturity_min": "stable", "targets": ["hummbl-starter-kit"], "ship_required": False},
    {"primitive_type": "corpus_schema", "maturity_min": "beta", "targets": ["unified-frameworks"], "ship_required": False},
    {"primitive_type": "packet_format", "maturity_min": "beta", "targets": ["unified-frameworks"], "ship_required": False},
    {"primitive_type": "kernel_template", "maturity_min": "beta", "targets": ["hummbl-kernel-factory"], "ship_required": False},
    {"primitive_type": "factory_engine", "maturity_min": "beta", "targets": ["hummbl-kernel-factory"], "ship_required": False},
    {"primitive_type": "bus_protocol", "maturity_min": "beta", "targets": ["hummbl-bus"], "ship_required": False},
    {"primitive_type": "bridge_implementation", "maturity_min": "beta", "targets": ["hummbl-bus"], "ship_required": False},
    {"primitive_type": "academic_paper", "maturity_min": "stable", "targets": ["hummbl-research"], "ship_required": True},
    {"primitive_type": "nist_response", "maturity_min": "stable", "targets": ["hummbl-research"], "ship_required": True},
    {"primitive_type": "agent_skill", "maturity_min": "beta", "targets": [".agents", "founder-mode"], "ship_required": False},
    {"primitive_type": "guardrail_rule", "maturity_min": "beta", "targets": [".agents", "founder-mode"], "ship_required": False},
    {"primitive_type": "ci_workflow", "maturity_min": "beta", "targets": ["anvil-ci", "founder-mode"], "ship_required": False},
    {"primitive_type": "integration_test", "maturity_min": "beta", "targets": ["anvil-ci", "founder-mode"], "ship_required": False},
    {"primitive_type": "base120_model", "maturity_min": "stable", "targets": ["hummbl-governance", "hummbl-starter-kit", "hummbl-research"], "ship_required": False},
    {"primitive_type": "mental_model_catalog", "maturity_min": "stable", "targets": ["hummbl-governance", "hummbl-starter-kit", "hummbl-research"], "ship_required": False},
    {"primitive_type": "security_countermeasure", "maturity_min": "beta", "targets": ["hummbl-governance", "unified-frameworks", "anvil-ci"], "ship_required": False},
    # Fallback
    {"primitive_type": "_default", "maturity_min": "alpha", "targets": ["founder-mode"], "ship_required": False},
]

MATURITY_ORDER = {"alpha": 0, "beta": 1, "stable": 2, "deprecated": 3}

SENSITIVITY_HIERARCHY = {"Base120": 0, "Domain120": 1, "BaseN": 2, "Personal": 3}

METASTASIS_RULES = [
    # (from_host, to_host, condition, severity, sensitivity_trigger)
    {"from": "founder-mode", "to": "hummbl-research", "condition": "fleet_doctrine OR ttx_wargame", "severity": "P0", "sensitivity_trigger": None},
    {"from": ".agents", "to": "hummbl-governance", "condition": "guardrail_rule with machine-local secrets", "severity": "P0", "sensitivity_trigger": "BaseN"},
    {"from": "founder-mode", "to": "unified-frameworks", "condition": "BaseN material", "severity": "P0", "sensitivity_trigger": "BaseN"},
    {"from": "founder-mode", "to": "ownward-app", "condition": "consumer_ui_component without ship receipt", "severity": "P1", "sensitivity_trigger": None},
    {"from": "hummbl-research", "to": "founder-mode", "condition": "academic_paper with unpublished data", "severity": "P2", "sensitivity_trigger": None},
]

# =============================================================================
# FIELD TYPE CONFIGURATION — Per FIELD_TAXONOMY_DOCTRINE_2026-06-18
# =============================================================================

FIELD_TYPE_CONFIG = {
    "greenfield": {
        "scavenge_from": True,
        "scavenge_to": True,
        "routing": "free",  # Route to any host per primitive_type rules
        "receipt_required": True,
        "notes": "Full autonomy within greenfield rules",
    },
    "brownfield": {
        "scavenge_from": "primitives_only",
        "scavenge_to": "greenfield_successor",
        "routing": "restricted",  # Extract primitives only, compatibility check
        "receipt_required": True,
        "notes": "Legacy code: extract primitives with compatibility review",
    },
    "yellowfield": {
        "scavenge_from": False,
        "scavenge_to": False,
        "routing": "forbidden",  # Terminal: no extraction
        "receipt_required": False,
        "notes": "Deprecated: dead material is compost, not food",
    },
    "redfield": {
        "scavenge_from": "patterns_only",
        "scavenge_to": False,
        "routing": "patterns_only",  # Extract patterns/configs, never code
        "receipt_required": True,
        "notes": "Safety-critical: patterns only, never code. Operator signature required.",
    },
    "blackfield": {
        "scavenge_from": False,
        "scavenge_to": False,
        "routing": "forbidden",  # Personal privacy absolute
        "receipt_required": False,
        "notes": "Personal/off-limits: zero agent access",
    },
    "whitefield": {
        "scavenge_from": True,
        "scavenge_to": "N/A",
        "routing": "target_only",  # Other fields extract TO whitefield
        "receipt_required": False,
        "notes": "Public: extraction target, not source (for internal->public flows)",
    },
    "bluefield": {
        "scavenge_from": "patterns_only",
        "scavenge_to": "greenfield",
        "routing": "patterns_only",  # Extract patterns, not data
        "receipt_required": True,
        "notes": "Cloud: patterns/configs only, never customer data",
    },
    "greyfield": {
        "scavenge_from": "greenfield_zone_only",
        "scavenge_to": "greenfield_zone_to_any",
        "routing": "zone_dependent",  # Greenfield zone free, brownfield zone restricted
        "receipt_required": True,
        "notes": "Hybrid: greenfield zone extracts freely, brownfield zone requires review",
    },
}


# =============================================================================
# CORE FUNCTIONS
# =============================================================================

def normalize_weights():
    """Normalize host weights to sum to 1.0."""
    total = sum(h["weight"] for h in CANONICAL_HOSTS.values())
    return {k: v["weight"] / total for k, v in CANONICAL_HOSTS.items()}


def compute_lambda(extractions):
    """
    Compute λ_aggregate from extraction receipts.

    extractions: list of dicts with keys:
      - target_host: str
      - receipt_quality: float (0.0–1.0)
      - evidence_value: float (0.0–1.0)
      - artifacts_extracted: int
      - artifacts_read: int
    """
    weights = normalize_weights()
    lambdas = {}

    for host, config in CANONICAL_HOSTS.items():
        host_extractions = [e for e in extractions if e.get("target_host") == host]
        if not host_extractions:
            lambdas[host] = 0.0
            continue

        weighted_sum = sum(
            e["receipt_quality"] * min(e["evidence_value"], 1.0)
            for e in host_extractions
        )

        # Denominator: count of live material in source repo (simplified)
        # In production, this queries necrosis scanner
        live_material = max(len(host_extractions), 1)
        lambdas[host] = weighted_sum / live_material

    aggregate = sum(lambdas[h] * weights[h] for h in lambdas)
    return {"aggregate": aggregate, "per_host": lambdas}


def route_extraction(
    primitive_type,
    maturity,
    sensitivity,
    source_repo,
    files=None,
    field_type="greenfield",
    surface_kind="operational_surface",
    field_profile=None,
):
    """
    Determine target host(s) for an extraction.

    Args:
      field_profile: Explicit four-coordinate v2 input when supplied.
      field_type: Deprecated v1 compatibility value. It never authorizes action.
      surface_kind: Structural kind. Legacy blackfield input is translated to
                    exposure:black and returned as operational_surface.

    Returns: {
      "target_hosts": [str],
      "ship_required": bool,
      "violations": [str],
      "rationale": str,
      "field_constraints": [str],
    }
    """
    compatibility_notes = []
    profile_source = "explicit"
    legacy_surface_black = surface_kind == "blackfield"
    if surface_kind == "primitive_or_repo":
        surface_kind = "operational_surface"
        compatibility_notes.append(
            "Legacy surface_kind:primitive_or_repo normalized to operational_surface."
        )
    if legacy_surface_black:
        surface_kind = "operational_surface"
        compatibility_notes.append(
            "Legacy surface_kind:blackfield translated to exposure:black; structural kind normalized."
        )
    if field_profile is None:
        profile_source = "legacy_compatibility"
        if legacy_surface_black:
            field_type = "blackfield"
        try:
            translation = profile_from_legacy(field_type)
        except ValueError as exc:
            return {
                "target_hosts": [],
                "ship_required": False,
                "violations": [f"INVALID LEGACY FIELD: {exc}"],
                "rationale": "No routing performed.",
                "field_constraints": [],
                "surface_kind": surface_kind,
                "surface_constraints": [],
                "field_profile_version": SCHEMA_VERSION,
                "field_profile": None,
                "field_profile_source": profile_source,
            }
        field_profile = translation.field_profile
        compatibility_notes.append(
            "Legacy field is non-authoritative; unresolved coordinates: "
            + ", ".join(translation.unresolved)
        )
    else:
        field_profile = dict(field_profile)
        if legacy_surface_black:
            field_profile["exposure"] = "black"

    profile_errors = validate_field_profile(field_profile)
    if profile_errors:
        return {
            "target_hosts": [],
            "ship_required": False,
            "violations": [f"INVALID FIELD PROFILE: {message}" for message in profile_errors],
            "rationale": "No routing performed.",
            "field_constraints": [],
            "surface_kind": surface_kind,
            "surface_constraints": [],
            "field_profile_version": SCHEMA_VERSION,
            "field_profile": field_profile,
            "field_profile_source": profile_source,
        }

    legacy_projection = project_legacy_field(field_profile)
    profile_context = {
        "field_profile_version": SCHEMA_VERSION,
        "field_profile": field_profile,
        "field_profile_source": profile_source,
        "legacy_projection": {"value": legacy_projection, "authoritative": False},
        "active_constraints": active_constraints(field_profile),
        "compatibility_notes": compatibility_notes,
    }

    # Find matching routing rule
    rule = None
    for r in ROUTING_RULES:
        if r["primitive_type"] == primitive_type:
            rule = r
            break
    if rule is None:
        rule = [r for r in ROUTING_RULES if r["primitive_type"] == "_default"][0]

    surface_config = SURFACE_KIND_CONFIG.get(surface_kind, SURFACE_KIND_CONFIG["primitive_or_repo"])
    surface_constraints = [f"SURFACE_KIND {surface_kind}: {surface_config['constraint']}"]

    if field_profile["exposure"] == "black":
        return {
            "target_hosts": [],
            "ship_required": False,
            "violations": ["BLACKFIELD: Personal repos are off-limits. Zero agent access."],
            "rationale": "Source has exposure:black. Privacy is absolute.",
            "field_constraints": ["forbidden: blackfield material never touched by agents"],
            "surface_kind": surface_kind,
            "surface_constraints": surface_constraints,
            **profile_context,
        }

    if field_profile["lifecycle"] == "yellow":
        return {
            "target_hosts": [],
            "ship_required": False,
            "violations": ["YELLOWFIELD: Deprecated repos are terminal. No extraction permitted."],
            "rationale": f"{source_repo} has lifecycle:yellow and is terminal.",
            "field_constraints": ["forbidden: yellowfield material never extracted"],
            "surface_kind": surface_kind,
            "surface_constraints": surface_constraints,
            **profile_context,
        }

    # Maturity check
    if MATURITY_ORDER.get(maturity, 0) < MATURITY_ORDER.get(rule["maturity_min"], 0):
        safety_constraints = []
        if field_profile["criticality"] == "red":
            safety_constraints.append(
                "REDFIELD: Safety gate remains active; operator approval is required."
            )
        return {
            "target_hosts": ["founder-mode"],
            "ship_required": field_profile["criticality"] == "red",
            "violations": [f"Maturity {maturity} below minimum {rule['maturity_min']} for {primitive_type}"],
            "rationale": f"Primitive too immature for external extraction. Route to founder-mode ONLY.",
            "field_constraints": safety_constraints,
            "surface_kind": surface_kind,
            "surface_constraints": surface_constraints,
            **profile_context,
        }

    # Sensitivity must be allowed by every target in a multi-target route.
    disallowed_targets = [
        target
        for target in rule["targets"]
        if sensitivity not in CANONICAL_HOSTS[target]["sensitivity_allowed"]
    ]

    if disallowed_targets:
        return {
            "target_hosts": ["founder-mode"],
            "ship_required": True,
            "violations": [
                f"Sensitivity {sensitivity} not allowed for {primitive_type} on targets {disallowed_targets}"
            ],
            "rationale": f"{sensitivity} material restricted to founder-mode. Operator ship receipt required.",
            "surface_kind": surface_kind,
            "surface_constraints": surface_constraints,
            **profile_context,
        }

    # Metastasis check
    violations = []
    for mrule in METASTASIS_RULES:
        if mrule["from"] == source_repo:
            for target in rule["targets"]:
                if mrule["to"] == target:
                    # Skip if sensitivity trigger doesn't match
                    if mrule.get("sensitivity_trigger") and mrule["sensitivity_trigger"] != sensitivity:
                        continue
                    violations.append(
                        f"METASTASIS: {source_repo} -> {target} violates rule: {mrule['condition']} [{mrule['severity']}]"
                    )

    # Field-type routing constraints (FIELD_TAXONOMY_DOCTRINE)
    field_constraints = []
    field_config = FIELD_TYPE_CONFIG.get(legacy_projection, FIELD_TYPE_CONFIG["greenfield"])

    if field_profile["criticality"] == "red":
        if primitive_type not in ["bus_protocol", "ci_workflow", "guardrail_rule"]:
            field_constraints.append(
                "REDFIELD: Only patterns/configs may be extracted (bus_protocol, ci_workflow, guardrail_rule). "
                "Code extraction is forbidden for safety-critical services."
            )
            # Filter targets to founder-mode only for redfield patterns
            rule_targets = ["founder-mode"]
        else:
            rule_targets = rule["targets"]
            field_constraints.append("REDFIELD: Pattern extraction approved for safety-critical infrastructure.")
    else:
        rule_targets = rule["targets"]

    if field_profile["lifecycle"] == "brown":
        field_constraints.append(
            "BROWNFIELD: Primitive extraction only. Compatibility bridge required. "
            "Verify no downstream consumers broken before removal."
        )

    if field_profile["hosting"] in {"blue", "hybrid"}:
        field_constraints.append(
            f"HOSTING {field_profile['hosting'].upper()}: Patterns/configs only. Never extract customer data. "
            "Egress guard approval required."
        )
        if primitive_type not in ["bus_protocol", "ci_workflow", "guardrail_rule", "bridge_implementation"]:
            rule_targets = ["founder-mode"]

    if field_profile["lifecycle"] == "grey":
        field_constraints.append(
            "GREYFIELD: Greenfield zone extracts freely. Brownfield zone requires compatibility review. "
            "Ensure files are in greenfield zone (check # ZONE: greenfield header)."
        )

    if field_profile["exposure"] == "white":
        field_constraints.append(
            "WHITEFIELD: Public extraction target. Ensure no internal jargon or secrets in extracted material."
        )

    return {
        "target_hosts": rule_targets,
        "ship_required": rule["ship_required"] or field_config["receipt_required"],
        "violations": violations,
        "rationale": f"{primitive_type} [{maturity}, {sensitivity}, {legacy_projection} compatibility projection] from {source_repo} -> {rule_targets}",
        "field_constraints": field_constraints,
        "surface_kind": surface_kind,
        "surface_constraints": surface_constraints,
        **profile_context,
    }


def generate_receipt(source_repo, primitive_type, target_hosts, files, agent="devin"):
    """Generate a canonical extraction receipt."""
    evidence = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "agent": agent,
        "source_repo": source_repo,
        "primitive_type": primitive_type,
        "target_hosts": target_hosts,
        "files": files or [],
        "evidence_hash": hashlib.sha256(
            json.dumps({"source": source_repo, "type": primitive_type, "files": files or []}, sort_keys=True).encode()
        ).hexdigest()[:16],
    }
    return evidence


def validate_receipt(receipt):
    """Validate an extraction receipt."""
    required_keys = ["timestamp", "agent", "source_repo", "primitive_type", "target_hosts", "evidence_hash"]
    errors = []
    for key in required_keys:
        if key not in receipt:
            errors.append(f"Missing required key: {key}")

    if "files" in receipt and receipt["files"]:
        # Verify files exist in source repo
        source_path = CANONICAL_HOSTS.get(receipt["source_repo"], {}).get("path")
        if source_path:
            for f in receipt["files"]:
                full_path = os.path.join(source_path, f)
                if not os.path.exists(full_path):
                    errors.append(f"File not found: {f}")

    # Verify evidence hash
    expected_hash = hashlib.sha256(
        json.dumps({
            "source": receipt.get("source_repo"),
            "type": receipt.get("primitive_type"),
            "files": receipt.get("files", []),
        }, sort_keys=True).encode()
    ).hexdigest()[:16]

    if receipt.get("evidence_hash") != expected_hash:
        errors.append("Evidence hash mismatch — receipt may be tampered or incorrectly generated")

    return {"valid": len(errors) == 0, "errors": errors}


def scan_local_repos(base_path="C:/Users/Owner/PROJECTS"):
    """Scan filesystem for git repos and generate inventory."""
    inventory = []
    base = Path(base_path)

    if not base.exists():
        return {"error": f"Path not found: {base_path}"}

    for item in base.iterdir():
        if not item.is_dir():
            continue
        if _HAS_CLASSIFIER:
            classification = _classify_repo(str(item))
            profile = classification.get("field_profile") or {}
            if profile.get("exposure") == "black":
                inventory.append({
                    "name": "[redacted-blackfield]",
                    "path": "[redacted]",
                    "has_git": None,
                    "remote": None,
                    "is_git_tracked": None,
                    "field": "blackfield",
                    "field_profile": profile,
                    "surface_kind": "operational_surface",
                })
                continue
        git_dir = item / ".git"
        has_git = git_dir.exists()

        remote = None
        if has_git:
            try:
                result = subprocess.run(
                    ["git", "-C", str(item), "remote", "get-url", "origin"],
                    capture_output=True, text=True, timeout=5
                )
                if result.returncode == 0:
                    remote = result.stdout.strip()
            except Exception:
                pass

        inventory.append({
            "name": item.name,
            "path": str(item),
            "has_git": has_git,
            "remote": remote,
            "is_git_tracked": has_git and remote is not None,
        })

    return {
        "total_dirs": len(inventory),
        "git_repos": sum(1 for r in inventory if r["has_git"]),
        "tracked_repos": sum(1 for r in inventory if r["is_git_tracked"]),
        "repos": sorted(inventory, key=lambda x: x["name"]),
    }


# =============================================================================
# CLI
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Multi-Target Scavenging Router")
    subparsers = parser.add_subparsers(dest="command")

    # route
    route_parser = subparsers.add_parser("route", help="Route an extraction")
    route_parser.add_argument("--source-repo", required=True)
    route_parser.add_argument("--primitive-type", required=True)
    route_parser.add_argument("--maturity", default="alpha", choices=["alpha", "beta", "stable", "deprecated"])
    route_parser.add_argument("--sensitivity", default="Base120", choices=["Base120", "Domain120", "BaseN", "Personal"])
    route_parser.add_argument("--field-type", default="greenfield",
                              choices=["greenfield", "brownfield", "yellowfield", "redfield",
                                       "blackfield", "whitefield", "bluefield", "greyfield"],
                              help="Deprecated v1 compatibility projection; never an authorization basis")
    route_parser.add_argument("--lifecycle", choices=["green", "brown", "grey", "yellow"])
    route_parser.add_argument("--exposure", choices=["black", "internal", "white"])
    route_parser.add_argument("--hosting", choices=["local", "blue", "hybrid"])
    route_parser.add_argument("--criticality", choices=["standard", "red"])
    route_parser.add_argument("--surface-kind", default="operational_surface",
                              choices=["platform", "platform_candidate", "primitive",
                                       "lane_artifact", "operational_surface", "blackfield",
                                       "primitive_or_repo"],
                              help="Platform/primitive boundary classification")
    route_parser.add_argument("--auto-classify", action="store_true",
                              help="Auto-detect field type from source repo metadata using nexus_field_classifier")
    route_parser.add_argument("--files", nargs="*", default=[])
    route_parser.add_argument("--agent", default="devin")

    # validate
    validate_parser = subparsers.add_parser("validate", help="Validate a receipt")
    validate_parser.add_argument("--receipt", required=True, help="Path to receipt JSON")

    # scan
    scan_parser = subparsers.add_parser("scan", help="Scan local repos")
    scan_parser.add_argument("--path", default="C:/Users/Owner/PROJECTS")
    scan_parser.add_argument("--output", default="inventory.json")

    # lambda
    lambda_parser = subparsers.add_parser("lambda", help="Compute λ from receipts")
    lambda_parser.add_argument("--receipts", nargs="+", required=True, help="Paths to receipt JSONs")

    args = parser.parse_args()

    if args.command == "route":
        field_type = args.field_type
        surface_kind = args.surface_kind
        coordinates = [args.lifecycle, args.exposure, args.hosting, args.criticality]
        if any(value is not None for value in coordinates) and not all(value is not None for value in coordinates):
            parser.error("--lifecycle, --exposure, --hosting, and --criticality must be supplied together")
        field_profile = None
        if all(value is not None for value in coordinates):
            field_profile = {
                "lifecycle": args.lifecycle,
                "exposure": args.exposure,
                "hosting": args.hosting,
                "criticality": args.criticality,
            }
        auto_classify_note = None

        if args.auto_classify:
            if _HAS_CLASSIFIER:
                repo_path = CANONICAL_HOSTS.get(args.source_repo, {}).get("path")
                if repo_path and os.path.exists(repo_path):
                    classification = _classify_repo(repo_path)
                    detected = classification.get("field", args.field_type)
                    field_type = detected
                    field_profile = classification.get("field_profile")
                    surface_kind = classification.get("surface_kind", surface_kind)
                    auto_classify_note = (
                        f"Auto-classified as {detected}, surface_kind={surface_kind} "
                        f"(confidence: {classification.get('confidence', 0)})"
                    )
                else:
                    auto_classify_note = f"Auto-classify skipped: repo path not found for {args.source_repo}"
            else:
                auto_classify_note = "Auto-classify unavailable: nexus_field_classifier.py not found"

        result = route_extraction(
            primitive_type=args.primitive_type,
            maturity=args.maturity,
            sensitivity=args.sensitivity,
            source_repo=args.source_repo,
            files=args.files,
            field_type=field_type,
            surface_kind=surface_kind,
            field_profile=field_profile,
        )

        if auto_classify_note:
            result["rationale"] = f"{auto_classify_note} | {result['rationale']}"
        receipt = generate_receipt(
            source_repo=args.source_repo,
            primitive_type=args.primitive_type,
            target_hosts=result["target_hosts"],
            files=args.files,
            agent=args.agent,
        )
        output = {
            "routing": result,
            "receipt": receipt,
        }
        print(json.dumps(output, indent=2))

    elif args.command == "validate":
        with open(args.receipt) as f:
            receipt = json.load(f)
        result = validate_receipt(receipt)
        print(json.dumps(result, indent=2))

    elif args.command == "scan":
        result = scan_local_repos(args.path)
        with open(args.output, "w") as f:
            json.dump(result, f, indent=2)
        print(f"Scanned {result['total_dirs']} directories. Found {result['git_repos']} git repos.")
        print(f"Inventory written to: {args.output}")

    elif args.command == "lambda":
        extractions = []
        for path in args.receipts:
            with open(path) as f:
                receipt = json.load(f)
            extractions.append({
                "target_host": receipt.get("target_hosts", ["founder-mode"])[0],
                "receipt_quality": 1.0,  # Simplified; in production, verified by auditor
                "evidence_value": len(receipt.get("files", [])) / max(len(receipt.get("files", [])), 1),
            })
        result = compute_lambda(extractions)
        print(json.dumps(result, indent=2))

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
