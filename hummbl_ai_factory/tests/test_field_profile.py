"""Tests for field-profile v2 semantics and cohort launch gating."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import greenfield_repo_template
from field_profile import (
    active_constraints,
    profile_from_legacy,
    project_legacy_field,
    record_for_profile,
    validate_field_profile,
)


class TestFieldProfile(unittest.TestCase):
    def test_projection_uses_enforcement_precedence(self):
        profile = {
            "lifecycle": "yellow",
            "exposure": "white",
            "hosting": "blue",
            "criticality": "red",
        }
        self.assertEqual(project_legacy_field(profile), "yellowfield")
        self.assertEqual(
            active_constraints(profile),
            ["lifecycle:yellow", "criticality:red", "hosting:blue", "exposure:white"],
        )

    def test_black_precedes_every_other_coordinate(self):
        profile = {
            "lifecycle": "yellow",
            "exposure": "black",
            "hosting": "hybrid",
            "criticality": "red",
        }
        self.assertEqual(project_legacy_field(profile), "blackfield")
        self.assertEqual(active_constraints(profile)[0], "exposure:black")

    def test_legacy_translation_is_non_authoritative_and_unresolved(self):
        translation = profile_from_legacy("bluefield")
        self.assertEqual(translation.field_profile["hosting"], "blue")
        self.assertFalse(translation.authoritative)
        self.assertEqual(set(translation.unresolved), {"lifecycle", "exposure", "criticality"})

    def test_grey_legacy_translation_preserves_both_candidate_dimensions(self):
        translation = profile_from_legacy("greyfield")
        self.assertEqual(translation.field_profile["lifecycle"], "grey")
        self.assertEqual(translation.field_profile["hosting"], "hybrid")
        self.assertEqual(set(translation.unresolved), {"exposure", "criticality"})

    def test_record_marks_projection_non_authoritative(self):
        record = record_for_profile({
            "lifecycle": "green",
            "exposure": "internal",
            "hosting": "local",
            "criticality": "standard",
        })
        self.assertEqual(record["legacy_projection"]["value"], "greenfield")
        self.assertIs(record["legacy_projection"]["authoritative"], False)

    def test_validation_requires_every_coordinate(self):
        self.assertTrue(validate_field_profile({"lifecycle": "green"}))


class TestGreenfieldTemplateGate(unittest.TestCase):
    def setUp(self):
        self.profile = {
            "lifecycle": "green",
            "exposure": "internal",
            "hosting": "local",
            "criticality": "standard",
        }

    def test_missing_profile_fails_before_filesystem_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            previous = greenfield_repo_template.GREENFIELD_BASE
            greenfield_repo_template.GREENFIELD_BASE = tmp
            try:
                result = greenfield_repo_template.create_repo("missing-profile", "experimental", "Base120")
                self.assertIn("error", result)
                self.assertFalse(os.path.exists(os.path.join(tmp, "missing-profile")))
            finally:
                greenfield_repo_template.GREENFIELD_BASE = previous

    def test_cohort_requires_separate_launch_authorization(self):
        with tempfile.TemporaryDirectory() as tmp:
            previous = greenfield_repo_template.GREENFIELD_BASE
            greenfield_repo_template.GREENFIELD_BASE = tmp
            try:
                result = greenfield_repo_template.create_repo(
                    "cohort-repo",
                    "experimental",
                    "Base120",
                    field_profile=self.profile,
                    cohort_id="greenfield-cohort-v1",
                )
                self.assertEqual(result["gate"], "template_locked_pending_separate_operator_launch_decision")
                self.assertFalse(os.path.exists(os.path.join(tmp, "cohort-repo")))
            finally:
                greenfield_repo_template.GREENFIELD_BASE = previous

    def test_public_profile_rejects_non_public_sensitivity(self):
        profile = dict(self.profile, exposure="white")
        result = greenfield_repo_template.create_repo(
            "public-repo", "experimental", "Personal", field_profile=profile
        )
        self.assertIn("requires Base120", result["error"])


if __name__ == "__main__":
    unittest.main()
