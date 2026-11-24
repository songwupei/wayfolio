"""place 级 display.yaml 的单测。"""

import tempfile
import unittest
from pathlib import Path

import yaml

from wayfolio.display import load_display


class TestDisplay(unittest.TestCase):
    def _load(self, data: dict, paper: str):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "display.yaml"
            path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
            return load_display(path, paper)

    def test_a4_boundary_off(self):
        cfg = self._load({"display": {"a4": {"pois": True, "trip": True, "boundary": False}}}, "a4")
        self.assertTrue(cfg["trip"])
        self.assertFalse(cfg["boundary"])

    def test_a0_boundary_on(self):
        cfg = self._load({"display": {"a0": {"pois": True, "trip": True, "boundary": True}}}, "a0")
        self.assertTrue(cfg["boundary"])
        self.assertTrue(cfg["amap_labels"])

    def test_missing_falls_back(self):
        cfg = load_display(None, "a4")
        self.assertTrue(cfg["pois"])
        self.assertFalse(cfg["boundary"])


if __name__ == "__main__":
    unittest.main()
