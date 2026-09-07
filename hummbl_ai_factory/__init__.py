"""HUMMBL AI Factory — stdlib routers for extraction, classification, and simulation.

Python 3.11+. No third-party runtime dependencies.
"""

from __future__ import annotations

__version__ = "0.2.0"

from hummbl_ai_factory.basen_tier import classify as classify_basen_tier
from hummbl_ai_factory.paths import agents_root, projects_root, schema_dir

__all__ = [
    "__version__",
    "agents_root",
    "classify_basen_tier",
    "projects_root",
    "schema_dir",
    "extraction_router",
    "free_intelligence_router",
    "nexus_field_classifier",
    "ai_factory_queue",
]
