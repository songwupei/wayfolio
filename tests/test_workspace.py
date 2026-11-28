"""公开工作区与启动器参数单测。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from wayfolio.launcher import _extract_root
from wayfolio.paths import template_root
from wayfolio.workspace import init_workspace


class WorkspaceTests(unittest.TestCase):
    def test_template_exists(self):
        root = template_root()
        self.assertTrue((root / "data/places.yaml").exists())
        self.assertTrue((root / "data/demo/place.yaml").exists())
        self.assertTrue((root / "typst/poster_a3.typ").exists())
        self.assertTrue((root / "config/paper_a3.yaml").exists())
        self.assertTrue((root / "assets/amap-icons/badges/sight.png").exists())

    def test_init_creates_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = init_workspace(Path(tmp) / "map", force=True)
            self.assertTrue((dest / ".wayfolio-workspace").exists())
            self.assertTrue((dest / "data/demo/place.yaml").exists())
            self.assertTrue((dest / "config/vector.yaml").exists())
            self.assertTrue((dest / "themes/vector/midnight_blue.json").exists())
            self.assertTrue((dest / "cache").is_dir())
            self.assertTrue((dest / "out").is_dir())

    def test_extract_root(self):
        root, rest = _extract_root(["--root", "/tmp/x", "build", "--paper", "a3"])
        self.assertEqual(root, "/tmp/x")
        self.assertEqual(rest, ["build", "--paper", "a3"])
        root, rest = _extract_root(["--root=/tmp/y", "demo"])
        self.assertEqual(root, "/tmp/y")
        self.assertEqual(rest, ["demo"])
        self.assertEqual(_extract_root(["build"]), (None, ["build"]))


if __name__ == "__main__":
    unittest.main()
