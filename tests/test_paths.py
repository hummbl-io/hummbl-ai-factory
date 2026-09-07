"""Portable path and host resolution tests."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hummbl_ai_factory.extraction_router import host_fs_path
from hummbl_ai_factory.paths import projects_root, schema_dir


class TestProjectsRoot(unittest.TestCase):
    def test_env_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"HUMMBL_PROJECTS_DIR": tmp}, clear=False):
                self.assertEqual(projects_root(), Path(tmp))

    def test_schema_dir_exists(self):
        root = schema_dir()
        self.assertTrue((root / "simulation_job.schema.json").is_file())


class TestHostFsPath(unittest.TestCase):
    def test_relative_under_projects(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"HUMMBL_PROJECTS_DIR": tmp}, clear=False):
                path = Path(host_fs_path("hummbl-bus"))
                self.assertEqual(path, Path(tmp) / "hummbl-bus")

    def test_agents_root_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"HUMMBL_AGENTS_DIR": tmp}, clear=False):
                self.assertEqual(Path(host_fs_path(".agents")), Path(tmp))


class TestNoAnvilHomeInRuntime(unittest.TestCase):
    def test_python_sources_have_no_anvil_home(self):
        pkg = Path(__file__).resolve().parents[1] / "hummbl_ai_factory"
        hits = []
        for path in pkg.glob("*.py"):
            text = path.read_text(encoding="utf-8")
            if "C:/Users/Owner" in text or r"C:\Users\Owner" in text:
                hits.append(path.name)
        self.assertEqual(hits, [])
