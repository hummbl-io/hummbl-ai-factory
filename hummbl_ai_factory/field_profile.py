"""Field-profile v2 primitives shared by factory consumers.

The structured profile is authoritative input. Legacy single-color values are
accepted only as explicitly non-authoritative compatibility data.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

SCHEMA_VERSION = "hummbl.field-profile.v2"

FIELD_PROFILE_VALUES = {
    "lifecycle": frozenset({"green", "brown", "grey", "yellow"}),
    "exposure": frozenset({"black", "internal", "white"}),
    "hosting": frozenset({"local", "blue", "hybrid"}),
    "criticality": frozenset({"standard", "red"}),
}

LEGACY_FIELDS = frozenset({
    "greenfield", "brownfield", "greyfield", "yellowfield",
    "blackfield", "whitefield", "bluefield", "redfield",
})

ENFORCEMENT_ORDER = (
    "exposure:black",
    "lifecycle:yellow",
    "criticality:red",
    "hosting:blue_or_hybrid",
    "exposure:white",
    "lifecycle:remaining",
)

STRUCTURAL_SURFACE_KINDS = frozenset({
    "platform", "platform_candidate", "primitive", "lane_artifact",
    "operational_surface",
})


@dataclass(frozen=True)
class LegacyTranslation:
    """A conservative compatibility translation, never an authorization."""

    field_profile: dict[str, str]
    unresolved: tuple[str, ...]
    authoritative: bool = False


def validate_field_profile(profile: object) -> list[str]:
    """Return validation errors for a bare four-coordinate profile."""
    if not isinstance(profile, Mapping):
        return ["field_profile must be an object"]
    errors: list[str] = []
    unknown = sorted(set(profile) - set(FIELD_PROFILE_VALUES))
    if unknown:
        errors.append(f"unknown field_profile coordinates: {unknown}")
    for coordinate, allowed in FIELD_PROFILE_VALUES.items():
        value = profile.get(coordinate)
        if value not in allowed:
            errors.append(f"field_profile.{coordinate}={value!r} is invalid")
    return errors


def project_legacy_field(profile: Mapping[str, str]) -> str:
    """Derive the non-authoritative v1 display value using D3 precedence."""
    errors = validate_field_profile(profile)
    if errors:
        raise ValueError("; ".join(errors))
    if profile["exposure"] == "black":
        return "blackfield"
    if profile["lifecycle"] == "yellow":
        return "yellowfield"
    if profile["criticality"] == "red":
        return "redfield"
    if profile["hosting"] in {"blue", "hybrid"}:
        return "bluefield"
    if profile["exposure"] == "white":
        return "whitefield"
    return f"{profile['lifecycle']}field"


def profile_from_legacy(field: str) -> LegacyTranslation:
    """Translate only the fact an old value actually establishes.

    Neutral fillers make the result structurally valid for compatibility APIs;
    ``unresolved`` records why it cannot be treated as authoritative.
    """
    if field not in LEGACY_FIELDS:
        raise ValueError(f"unknown legacy field: {field}")
    profile = {
        "lifecycle": "green",
        "exposure": "internal",
        "hosting": "local",
        "criticality": "standard",
    }
    if field == "greyfield":
        profile["lifecycle"] = "grey"
        profile["hosting"] = "hybrid"
        return LegacyTranslation(profile, ("exposure", "criticality"))
    established = {
        "greenfield": ("lifecycle", "green"),
        "brownfield": ("lifecycle", "brown"),
        "yellowfield": ("lifecycle", "yellow"),
        "blackfield": ("exposure", "black"),
        "whitefield": ("exposure", "white"),
        "bluefield": ("hosting", "blue"),
        "redfield": ("criticality", "red"),
    }
    coordinate, value = established[field]
    profile[coordinate] = value
    unresolved = tuple(key for key in FIELD_PROFILE_VALUES if key != coordinate)
    return LegacyTranslation(profile, unresolved)


def active_constraints(profile: Mapping[str, str]) -> list[str]:
    """Return matching constraints in canonical enforcement order."""
    errors = validate_field_profile(profile)
    if errors:
        raise ValueError("; ".join(errors))
    constraints: list[str] = []
    if profile["exposure"] == "black":
        constraints.append("exposure:black")
    if profile["lifecycle"] == "yellow":
        constraints.append("lifecycle:yellow")
    if profile["criticality"] == "red":
        constraints.append("criticality:red")
    if profile["hosting"] in {"blue", "hybrid"}:
        constraints.append(f"hosting:{profile['hosting']}")
    if profile["exposure"] == "white":
        constraints.append("exposure:white")
    if profile["lifecycle"] != "yellow":
        constraints.append(f"lifecycle:{profile['lifecycle']}")
    return constraints


def record_for_profile(profile: Mapping[str, str]) -> dict[str, object]:
    """Build a versioned record with an explicitly non-authoritative projection."""
    errors = validate_field_profile(profile)
    if errors:
        raise ValueError("; ".join(errors))
    normalized = dict(profile)
    return {
        "schema_version": SCHEMA_VERSION,
        "field_profile": normalized,
        "legacy_projection": {
            "value": project_legacy_field(normalized),
            "authoritative": False,
        },
    }
