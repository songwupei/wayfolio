from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from wayfolio.labels import load_labels_override


class LabelOverrideTests(unittest.TestCase):
    def test_load_sections(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "labels_override.yaml"
            path.write_text(
                """version: 1
labels:
  L-WATER-001:
    text: 北小湖
    lonlat: [116.31, 39.94]
    angle: -12
    size: 9
    offset: [0.4, -0.8]
    show: true
poi_labels:
  P-012:
    text: 行宫
    lonlat: [116.312, 39.941]
roads:
  - id: R-1
    text: 紫竹院路
    points: [[116.30, 39.94], [116.32, 39.95]]
    spacing: 40
""",
                encoding="utf-8",
            )
            data = load_labels_override(path)
            self.assertFalse(data.empty)
            self.assertEqual(data.labels["L-WATER-001"].text, "北小湖")
            self.assertEqual(data.labels["L-WATER-001"].lonlat, (116.31, 39.94))
            self.assertEqual(data.labels["L-WATER-001"].angle, -12)
            self.assertEqual(data.labels["L-WATER-001"].offset, (0.4, -0.8))
            self.assertEqual(data.poi_labels["P-012"].text, "行宫")
            self.assertEqual(data.roads[0]["spacing"], 40)

    def test_missing_file_is_empty(self):
        data = load_labels_override("/nonexistent/labels_override.yaml")
        self.assertTrue(data.empty)

    def test_invalid_lonlat(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "labels_override.yaml"
            path.write_text("labels:\n  A:\n    lonlat: [1, 2, 3]\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_labels_override(path)


if __name__ == "__main__":
    unittest.main()
