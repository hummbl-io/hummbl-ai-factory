"""Smoke tests for unique leftover modules already in the restore package."""

from __future__ import annotations

import inspect
import unittest

from hummbl_ai_factory import greenfield_repo_template
from hummbl_ai_factory.basen_tier import (
    classify,
    classify_with_context,
    is_governed,
    is_read,
)
from hummbl_ai_factory.greenfield_repo_template import TEMPLATES


class TestBasenTier(unittest.TestCase):
    def test_reads_are_tier_0(self):
        self.assertEqual(classify("bus_read"), 0)
        self.assertTrue(is_read("ledger_search"))
        self.assertFalse(is_governed("bus_read"))

    def test_unknown_writes_are_tier_1(self):
        self.assertEqual(classify("bus_post"), 1)

    def test_governed_are_tier_2(self):
        self.assertEqual(classify("kill_switch_engage"), 2)
        self.assertTrue(is_governed("idp_create_delegation"))

    def test_chain_promotes_to_tier_3(self):
        self.assertEqual(classify_with_context("idp_attest", previous_hash=None), 2)
        self.assertEqual(classify_with_context("idp_attest", previous_hash="abc"), 3)

    def test_read_does_not_promote(self):
        self.assertEqual(classify_with_context("bus_read", previous_hash="abc"), 0)


class TestGreenfieldTemplates(unittest.TestCase):
    def test_expected_domains(self):
        self.assertIn("infrastructure", TEMPLATES)
        self.assertIn("experimental", TEMPLATES)
        self.assertTrue(all("structure" in spec for spec in TEMPLATES.values()))

    def test_example_invocation_uses_restored_module(self):
        src = inspect.getsource(greenfield_repo_template)
        self.assertIn("hummbl_ai_factory.extraction_router", src)
        self.assertNotIn("founder_mode.services.extraction_router", src)
