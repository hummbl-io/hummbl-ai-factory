"""Smoke tests for restored AI Factory queue contracts."""

from __future__ import annotations

import unittest

from hummbl_ai_factory.ai_factory_queue import utc_now
from hummbl_ai_factory.machine_identity import current_machine_name


class TestUtcNow(unittest.TestCase):
    def test_zulu_format(self):
        stamp = utc_now()
        self.assertRegex(stamp, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class TestMachineIdentity(unittest.TestCase):
    def test_env_override(self):
        name = current_machine_name(env_vars=("HUMMBL_TEST_MACHINE",), default="fallback")
        self.assertTrue(isinstance(name, str) and len(name) > 0)
