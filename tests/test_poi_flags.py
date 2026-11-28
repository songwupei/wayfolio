"""POI 数据字段与显示开关的单测。"""

import unittest
from pathlib import Path

from wayfolio.grid import A0
from wayfolio.models import load_park, load_trip
from wayfolio.planner import build_poster_plan

ROOT = Path(__file__).resolve().parents[1]


class TestPoiFlags(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.park = load_park(ROOT / "tests" / "fixtures" / "park.yaml")
        cls.trip = load_trip(ROOT / "tests" / "fixtures" / "trip.yaml")

    def test_every_poi_has_raw_name_and_flags(self):
        self.assertEqual(len(self.park.pois), 44)
        for poi in self.park.pois:
            self.assertTrue(poi.raw_name, poi.id)
            self.assertIsInstance(poi.show_icon, bool)
            self.assertIsInstance(poi.show_label, bool)
            self.assertIsNotNone(poi.gcj, poi.id)

    def test_gcj_close_to_wgs84(self):
        from wayfolio.crs import gcj02_to_wgs84

        for poi in self.park.pois:
            lon, lat = gcj02_to_wgs84(*poi.gcj)
            self.assertAlmostEqual(lon, poi.lonlat[0], places=4)
            self.assertAlmostEqual(lat, poi.lonlat[1], places=4)

    def test_show_icon_and_label_are_independent(self):
        by_id = {poi.id: poi for poi in self.park.pois}
        by_id["P02"] = by_id["P02"].model_copy(update={"show_label": False})
        by_id["P03"] = by_id["P03"].model_copy(update={"show_icon": False})
        park = self.park.model_copy(update={"pois": list(by_id.values())})
        poster = build_poster_plan(park, self.trip, A0, lang="zh", labels="all")
        q = {item["id"]: item for item in poster.pages[0].pois}
        self.assertEqual(q["P02"]["show_icon"], True)
        self.assertEqual(q["P02"]["show_label"], False)
        self.assertEqual(q["P03"]["show_icon"], False)
        self.assertEqual(q["P03"]["show_label"], True)


if __name__ == "__main__":
    unittest.main()
