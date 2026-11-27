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


class AmapLabelSchemaTests(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]
    POIS = ROOT / "data/Beijing/Haidian/Zizhuyuan/pois_amap.yaml"
    BOUNDARY = ROOT / "data/Beijing/Haidian/Zizhuyuan/boundary.geojson"

    def test_label_rows_have_required_fields(self):
        import yaml

        data = yaml.safe_load(self.POIS.read_text(encoding="utf-8"))
        labels = [p for p in data["pois"] if p.get("feature_type") == "label"]
        self.assertGreater(len(labels), 0)
        ids = [p["id"] for p in labels]
        self.assertEqual(len(ids), len(set(ids)))
        for item in labels:
            self.assertTrue(item["name"])
            self.assertIn(item.get("kind"), {"water", "road", "area", "building"})
            self.assertEqual(len(item["lonlat"]), 2)
            self.assertIsInstance(item.get("label_size", 11), (int, float))

    def test_mergeable_rows_skips_existing_and_done(self):
        from tools.amap_labels import mergeable_rows

        rows = [
            {"text": "a", "current_id": "", "status": ""},
            {"text": "b", "current_id": "P01", "status": ""},
            {"text": "c", "current_id": "", "status": "existing"},
            {"text": "d", "current_id": "", "status": "done"},
            {"text": "e", "current_id": "", "status": "skip"},
            {"text": "f", "current_id": " ", "status": " "},
        ]
        self.assertEqual([row["text"] for row in mergeable_rows(rows)], ["a", "f"])

    def test_boundary_is_valid_closed_polygon(self):
        import json

        from shapely.geometry import shape

        data = json.loads(self.BOUNDARY.read_text(encoding="utf-8"))
        geom = shape(data["features"][0]["geometry"])
        self.assertTrue(geom.is_valid, geom.is_valid_reason if hasattr(geom, "is_valid_reason") else "")
        self.assertGreater(geom.area, 0)
        ring = list(geom.exterior.coords)
        self.assertEqual(ring[0], ring[-1])
        self.assertGreaterEqual(len(ring), 4)

    def test_display_amap_labels_override(self):
        from tempfile import TemporaryDirectory

        import yaml

        from wayfolio.display import load_display

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "display.yaml"
            path.write_text(
                yaml.safe_dump({"display": {"a0": {"amap_labels": False}}}),
                encoding="utf-8",
            )
            self.assertFalse(load_display(path, "a0")["amap_labels"])
            self.assertTrue(load_display(path, "a3")["amap_labels"])
