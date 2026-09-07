"""Smoke tests for restored proposal_loop (optional bus/kill-switch)."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hummbl_ai_factory import proposal_harness, proposal_loop
from hummbl_ai_factory.proposal_loop import (
    HAS_BUS_WRITER,
    HAS_KILL_SWITCH,
    LoopConfig,
    LoopState,
    _get_kill_switch_mode,
    _post_to_bus,
    load_or_init_state,
    save_state,
)


class TestLoopStateRoundTrip(unittest.TestCase):
    def test_missing_state_returns_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = load_or_init_state(Path(tmp))
            self.assertEqual(state.tick_count, 0)
            self.assertEqual(state.last_tick_id, "")

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = LoopState(tick_count=3, proposals_finalized=1, last_tick_id="t1")
            save_state(original, Path(tmp))
            loaded = load_or_init_state(Path(tmp))
            self.assertEqual(loaded.tick_count, 3)
            self.assertEqual(loaded.proposals_finalized, 1)
            self.assertEqual(loaded.last_tick_id, "t1")


class TestOptionalAdapters(unittest.TestCase):
    def test_kill_switch_mode_is_non_empty_string(self):
        with tempfile.TemporaryDirectory() as tmp:
            mode = _get_kill_switch_mode(Path(tmp))
            self.assertIsInstance(mode, str)
            self.assertTrue(len(mode) > 0)
            if not HAS_KILL_SWITCH:
                self.assertEqual(mode, "NORMAL")
            self.assertNotIn(mode, {"HALT_ALL", "EMERGENCY"})

    def test_bus_post_without_writer_does_not_raise(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = LoopConfig(
                repo_root=Path(tmp),
                bus_path=Path(tmp) / "messages.tsv",
                state_dir=Path(tmp) / "state",
                cognition_dir=Path(tmp) / "cognition",
            )
            _post_to_bus("proposal-loop", "all", "STATUS", "noop", config)

    def test_adapter_flags_are_bool(self):
        self.assertIsInstance(HAS_BUS_WRITER, bool)
        self.assertIsInstance(HAS_KILL_SWITCH, bool)


class TestCliStatus(unittest.TestCase):
    def test_status_prints_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "PROPOSAL_LOOP_REPO_ROOT": tmp,
                "PROPOSAL_LOOP_STATE_DIR": str(Path(tmp) / "state"),
            }
            with patch.dict(os.environ, env, clear=False):
                proposal_loop.main(["--status"])


class TestCliPendingEmpty(unittest.TestCase):
    def test_pending_without_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"PROPOSAL_LOOP_REPO_ROOT": tmp}
            with patch.dict(os.environ, env, clear=False):
                proposal_loop.main(["--pending"])

    def test_once_first_tick(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "PROPOSAL_LOOP_REPO_ROOT": tmp,
                "PROPOSAL_LOOP_STATE_DIR": str(Path(tmp) / "state"),
            }
            with patch.dict(os.environ, env, clear=False):
                proposal_loop.main(["--once"])


class TestHarnessIndexPaths(unittest.TestCase):
    def test_indexes_are_repo_local(self):
        for path in (
            proposal_harness.MASTER_INDEX,
            proposal_harness.ADR_INDEX,
            proposal_harness.SPEC_INDEX,
            proposal_harness.REGISTRY_INDEX,
            proposal_harness.CATALOG_INDEX,
        ):
            self.assertTrue(str(path).replace("\\", "/").startswith("docs/"))
            self.assertNotIn("founder-mode", str(path))


class TestConfigFromEnv(unittest.TestCase):
    def test_default_paths_are_repo_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"PROPOSAL_LOOP_REPO_ROOT": tmp}
            with patch.dict(os.environ, env, clear=False):
                config = LoopConfig.from_env()
            self.assertEqual(config.repo_root, Path(tmp))
            self.assertTrue(str(config.bus_path).replace("\\", "/").endswith("_state/coordination/messages.tsv"))
            self.assertNotIn("founder_mode", str(config.bus_path))
