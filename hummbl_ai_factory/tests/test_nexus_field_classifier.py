"""
Tests for nexus_field_classifier.py — stdlib-only.

Run: python -m pytest tests/ -v
"""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nexus_field_classifier import (
    batch_classify,
    classify_repo,
    heuristic_blackfield,
    heuristic_bluefield,
    heuristic_brownfield,
    heuristic_greenfield,
    heuristic_greyfield,
    heuristic_redfield,
    heuristic_whitefield,
    heuristic_yellowfield,
    surface_kind_for_name,
)


class TestBlackfieldHeuristic(unittest.TestCase):
    def test_personal_name_pattern(self):
        score, signals = heuristic_blackfield("/tmp/job-search-2026", [], "", None)
        self.assertGreater(score, 0)
        self.assertTrue(any("Blackfield denylist" in s for s in signals))

    def test_reubenbowlby_remote(self):
        score, signals = heuristic_blackfield("/tmp/coaching", [], "", "https://anvil.tail0ff7b3.ts.net/reubenbowlby/coaching.git")
        self.assertGreater(score, 0)
        self.assertTrue(any("reubenbowlby" in s for s in signals))

    def test_blackfield_marker(self):
        score, signals = heuristic_blackfield("/tmp/repo", ["BLACKFIELD.md"], "", None)
        self.assertEqual(score, 100)


class TestRedfieldHeuristic(unittest.TestCase):
    def test_kill_switch_name(self):
        score, signals = heuristic_redfield("/tmp/kill_switch_core", [], "", None)
        self.assertGreater(score, 0)
        self.assertTrue(any("kill_switch" in s for s in signals))

    def test_safety_invariants_file(self):
        score, signals = heuristic_redfield("/tmp/repo", ["SAFETY_INVARIANTS.md"], "", None)
        self.assertEqual(score, 100)

    def test_safety_term_in_readme(self):
        score, signals = heuristic_redfield("/tmp/repo", [], "This is a safety-critical service.", None)
        self.assertGreater(score, 0)


class TestYellowfieldHeuristic(unittest.TestCase):
    def test_archive_in_name(self):
        score, signals = heuristic_yellowfield("/tmp/ARCHIVED-something", [], "", None)
        # archive name (100) + empty repo fallback (60) = 160
        self.assertEqual(score, 160)

    def test_deprecated_in_readme(self):
        score, signals = heuristic_yellowfield("/tmp/repo", [], "This repo is deprecated. Do not use.", None)
        self.assertGreater(score, 0)

    def test_empty_repo(self):
        score, signals = heuristic_yellowfield("/tmp/repo", [".git"], "", None)
        self.assertGreater(score, 0)


class TestWhitefieldHeuristic(unittest.TestCase):
    def test_public_github_remote(self):
        score, signals = heuristic_whitefield("/tmp/repo", [], "", "https://github.com/hummbl-dev/repo.git")
        self.assertGreater(score, 0)

    def test_code_of_conduct(self):
        score, signals = heuristic_whitefield("/tmp/repo", ["CODE_OF_CONDUCT.md"], "", None)
        self.assertGreater(score, 0)


class TestBluefieldHeuristic(unittest.TestCase):
    def test_terraform_file(self):
        score, signals = heuristic_bluefield("/tmp/repo", ["terraform", "main.tf"], "", None)
        self.assertGreater(score, 0)

    def test_cloud_term_in_readme(self):
        score, signals = heuristic_bluefield("/tmp/repo", [], "Deploy to AWS cloud.", None)
        self.assertGreater(score, 0)


class TestGreyfieldHeuristic(unittest.TestCase):
    def test_greyfield_transition_md(self):
        score, signals = heuristic_greyfield("/tmp/repo", ["GREYFIELD_TRANSITION.md"], "", None)
        self.assertEqual(score, 100)


class TestBrownfieldHeuristic(unittest.TestCase):
    def test_technical_debt_md(self):
        score, signals = heuristic_brownfield("/tmp/repo", ["TECHNICAL_DEBT.md"], "", None)
        # debt marker (100) + no AGENTS.md (30) = 130
        self.assertEqual(score, 130)

    def test_no_agents_md(self):
        score, signals = heuristic_brownfield("/tmp/repo", [], "", None)
        self.assertGreater(score, 0)
        self.assertTrue(any("AGENTS.md" in s for s in signals))


class TestGreenfieldHeuristic(unittest.TestCase):
    def test_agents_md_present(self):
        score, signals = heuristic_greenfield("/tmp/repo", ["AGENTS.md"], "", None)
        self.assertGreater(score, 0)

    def test_greenfield_in_readme(self):
        score, signals = heuristic_greenfield("/tmp/repo", [], "Status: GREENFIELD", None)
        self.assertGreater(score, 0)


class TestClassifyRepo(unittest.TestCase):
    def test_classify_nonexistent_path(self):
        result = classify_repo("/tmp/does_not_exist_12345")
        self.assertEqual(result["field"], "unknown")
        self.assertEqual(result["confidence"], 0.0)

    def test_classify_blackfield_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Create a nested dir with personal name (temp dir itself has random name)
            repo = os.path.join(tmp, "job-search-2026")
            os.makedirs(repo)
            os.makedirs(os.path.join(repo, ".git"))
            with open(os.path.join(repo, "README.md"), "w") as f:
                f.write("# job-search-2026\nPersonal project.\n")
            result = classify_repo(repo)
            self.assertEqual(result["field"], "blackfield")
            self.assertEqual(result["name"], "[redacted-blackfield]")
            self.assertEqual(result["path"], "[redacted]")
            self.assertEqual(result["field_profile"]["exposure"], "black")
            self.assertFalse(result["legacy_field_authoritative"])
            self.assertEqual(result["surface_kind"], "operational_surface")

    def test_classify_greenfield_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".git"))
            with open(os.path.join(tmp, "AGENTS.md"), "w") as f:
                f.write("# AGENTS.md\n")
            os.makedirs(os.path.join(tmp, "src"))
            with open(os.path.join(tmp, "src", "main.py"), "w") as f:
                f.write("# main\n")
            result = classify_repo(tmp)
            self.assertEqual(result["field"], "greenfield")
            self.assertEqual(result["field_profile"]["lifecycle"], "green")
            self.assertEqual(result["surface_kind"], "operational_surface")
            self.assertGreater(result["confidence"], 0)

    def test_profile_preserves_coexisting_hosting_and_criticality(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".git"))
            with open(os.path.join(tmp, "README.md"), "w") as f:
                f.write("# Service\nSafety-critical deployment to AWS cloud.\n")
            with open(os.path.join(tmp, "AGENTS.md"), "w") as f:
                f.write("# AGENTS.md\n")
            os.makedirs(os.path.join(tmp, "terraform"))
            with open(os.path.join(tmp, "terraform", "main.tf"), "w") as f:
                f.write("# external runtime\n")
            with open(os.path.join(tmp, "SAFETY_INVARIANTS.md"), "w") as f:
                f.write("# Safety invariants\n")
            result = classify_repo(tmp)
            self.assertEqual(result["field_profile"]["hosting"], "blue")
            self.assertEqual(result["field_profile"]["criticality"], "red")
            self.assertEqual(result["field"], "redfield")

    def test_root_blackfield_marker_redacts_before_classification(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "BLACKFIELD.md"), "w") as f:
                f.write("off limits\n")
            result = classify_repo(tmp)
            self.assertEqual(result["field_profile"]["exposure"], "black")
            self.assertEqual(result["path"], "[redacted]")

    def test_personal_remote_denies_before_content_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess = __import__("subprocess")
            subprocess.run(["git", "init"], cwd=tmp, capture_output=True)
            subprocess.run(
                ["git", "remote", "add", "origin", "https://github.com/reubenbowlby/private.git"],
                cwd=tmp,
                capture_output=True,
            )
            with mock.patch("pathlib.Path.rglob", side_effect=AssertionError("content traversal occurred")):
                result = classify_repo(tmp)
            self.assertEqual(result["field_profile"]["exposure"], "black")
            self.assertEqual(result["remote"], None)

    def test_classify_yellowfield_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".git"))
            with open(os.path.join(tmp, "README.md"), "w") as f:
                f.write("# ARCHIVED-something\n> **Status**: DEPRECATED\n")
            result = classify_repo(tmp)
            self.assertEqual(result["field"], "yellowfield")

    def test_classify_whitefield_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".git"))
            with open(os.path.join(tmp, "CODE_OF_CONDUCT.md"), "w") as f:
                f.write("# Code of Conduct\n")
            with open(os.path.join(tmp, "README.md"), "w") as f:
                f.write("# Project\n")
            # Simulate public GitHub remote via git config
            subprocess = __import__("subprocess")
            subprocess.run(["git", "init"], cwd=tmp, capture_output=True)
            subprocess.run(["git", "remote", "add", "origin", "https://github.com/hummbl-dev/repo.git"], cwd=tmp, capture_output=True)
            result = classify_repo(tmp)
            self.assertEqual(result["field"], "whitefield")
            self.assertGreater(result["confidence"], 0)

    def test_batch_redacts_blackfield_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "job-search-2026")
            os.makedirs(os.path.join(repo, ".git"))
            result = batch_classify(tmp)

            self.assertEqual(result["summary"]["blackfield"], 1)
            self.assertEqual(result["results"][0]["name"], "[redacted-blackfield]")
            self.assertEqual(result["results"][0]["path"], "[redacted]")


class TestSurfaceKind(unittest.TestCase):
    def test_platform_candidate(self):
        self.assertEqual(surface_kind_for_name("/tmp/scavenger-mode"), "platform_candidate")

    def test_lane_artifact(self):
        self.assertEqual(surface_kind_for_name("/tmp/hummbl-production-site-audit"), "lane_artifact")

    def test_blackfield_is_not_a_surface_kind(self):
        self.assertEqual(surface_kind_for_name("/tmp/job-search-2026"), "operational_surface")


if __name__ == "__main__":
    unittest.main()
