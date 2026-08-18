"""Tests for field and surface-kind routing constraints."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from extraction_router import route_extraction


class TestFieldSurfaceRouting(unittest.TestCase):
    def test_blackfield_blocks_before_maturity_fallback(self):
        result = route_extraction(
            primitive_type="academic_paper",
            maturity="alpha",
            sensitivity="Base120",
            source_repo="personal-surface",
            field_type="blackfield",
            surface_kind="blackfield",
        )

        self.assertEqual(result["target_hosts"], [])
        self.assertTrue(any("BLACKFIELD" in v for v in result["violations"]))

    def test_yellowfield_blocks_extraction(self):
        result = route_extraction(
            primitive_type="fleet_doctrine",
            maturity="alpha",
            sensitivity="Base120",
            source_repo="archived-surface",
            field_type="yellowfield",
        )

        self.assertEqual(result["target_hosts"], [])
        self.assertTrue(any("YELLOWFIELD" in v for v in result["violations"]))

    def test_platform_candidate_surface_constraint_is_emitted(self):
        result = route_extraction(
            primitive_type="fleet_doctrine",
            maturity="alpha",
            sensitivity="Base120",
            source_repo="scavenger-mode",
            field_type="greenfield",
            surface_kind="platform_candidate",
        )

        self.assertEqual(result["surface_kind"], "platform_candidate")
        self.assertTrue(any("platform_candidate" in v for v in result["surface_constraints"]))


if __name__ == "__main__":
    unittest.main()
