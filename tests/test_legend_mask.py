from __future__ import annotations

import unittest

from wayfolio.legend_mask import apply_hidden, conflicts, legend_layer_keys


LEGEND = {
    "show": True,
    "levels": {
        "show": True,
        "items": [
            {"label": "一级 POI", "show": True, "levels": [1], "layer": "poi.level.1"},
            {"label": "二级 / 三级 POI", "show": True, "levels": [2, 3], "layer": "poi.level.2-3"},
        ],
    },
    "categories": {
        "show": True,
        "items": [
            {"label": "景点", "icon": "assets/amap-icons/badges/sight.png", "show": True, "category": "sight"},
            {"label": "餐饮", "icon": "assets/amap-icons/badges/food.png", "show": True, "category": "food"},
            {"label": "地铁站", "icon": "assets/amap-icons/badges/metro.png", "show": True, "layer": "transit.stations"},
        ],
    },
    "transit": {
        "show": True,
        "items": [
            {"label": "4号线", "show": True, "line": "M4"},
            {"label": "9号线", "show": True, "line": "M9"},
        ],
    },
    "grid": {"show": False, "label": "网格格线"},
    "boundary": {"show": True, "label": "公园边界"},
}


class LegendMaskTests(unittest.TestCase):
    def test_keys(self):
        keys = {k for k, _ in legend_layer_keys(LEGEND)}
        self.assertIn("poi.category.sight", keys)
        self.assertIn("transit.line.M4", keys)
        self.assertIn("transit.stations", keys)
        self.assertIn("poi.level.1", keys)

    def test_apply(self):
        out = apply_hidden(LEGEND, ["poi.category.food", "transit.line.M4"])
        self.assertFalse(out["categories"]["items"][1]["show"])
        self.assertFalse(out["transit"]["items"][0]["show"])
        self.assertTrue(out["categories"]["items"][0]["show"])

    def test_conflicts(self):
        display = {
            "amap_pois": True,
            "amap_poi_categories": ["sight", "food"],
            "amap_poi_levels": [1],
            "transit": True,
            "transit_lines": ["M4"],
            "transit_stations": False,
            "boundary": False,
            "grid": False,
        }
        found = conflicts(LEGEND, {"a3": display, "a0": display})
        self.assertNotIn("poi.category.sight", found)
        self.assertIn("transit.line.M9", found)
        self.assertIn("transit.stations", found)
        self.assertIn("poi.level.2-3", found)
        self.assertIn("boundary", found)
        self.assertEqual(conflicts(LEGEND, {"a3": display, "a0": display}, found), [])


if __name__ == "__main__":
    unittest.main()
