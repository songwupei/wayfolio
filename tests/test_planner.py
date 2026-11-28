import json
import unittest
from pathlib import Path

from wayfolio.basemap import Basemap
from wayfolio.crs import BBox, wgs84_to_gcj02
from wayfolio.grid import A4, locate_cell
from wayfolio.ir import build_ir, validate_ir
from wayfolio.models import load_park, load_trip, validate_pair
from wayfolio.planner import build_plan

ROOT = Path(__file__).resolve().parents[1]


class FakeProvider:
    name = "fake"

    def fetch(self, bbox: BBox, px, dpi, style=""):
        return Basemap(
            path=Path("cache/fake.png"),
            bbox=bbox,
            px=px,
            dpi=dpi,
            attribution="fake",
            provider=self.name,
        )


class TestPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.park = load_park(ROOT / "tests" / "fixtures" / "park.yaml")
        cls.trip = load_trip(ROOT / "tests" / "fixtures" / "trip.yaml")
        validate_pair(cls.park, cls.trip)
        cls.plan = build_plan(cls.park, cls.trip, A4)
        cls.pages = cls.plan.pages

    def test_page_order(self):
        types = [p.type for p in self.pages]
        self.assertEqual(types[:3], ["cover", "blank", "global_overview"])
        self.assertEqual(types.index("index") + 1, types.index("manual"))
        self.assertTrue(all(t == "blank" for t in types[types.index("manual") + 1 :]))
        self.assertEqual(types.count("day_overview"), 2)
        self.assertGreaterEqual(types.count("detail"), 2)

    def test_even_page_count_for_duplex(self):
        self.assertEqual(len(self.pages) % 2, 0)

    def test_display_numbers(self):
        self.assertIsNone(self.pages[0].display_no)
        self.assertIsNone(self.pages[1].display_no)
        numbered = [p for p in self.pages if p.display_no is not None]
        self.assertEqual([p.display_no for p in numbered], list(range(1, len(numbered) + 1)))
        self.assertEqual(numbered[0].type, "global_overview")
        self.assertEqual(self.plan.meta["page_offset"], 2)
        self.assertEqual(self.plan.meta["body_page_count"], len(numbered))

    def test_nav_targets_exist(self):
        displays = {p.display_no for p in self.pages if p.display_no is not None}
        for page in self.pages:
            for key, value in page.nav.items():
                items = value if isinstance(value, list) else [value]
                for item in items:
                    if isinstance(item, dict) and "page" in item:
                        self.assertIn(item["page"], displays, f"{page.title} nav.{key}")

    def test_cell_chain_links_both_ways(self):
        details = [p for p in self.pages if p.type == "detail"]
        by_key = {(p.day, p.cell): p for p in details}
        for page in details:
            if page.nav["next_cell"]:
                nxt = page.nav["next_cell"]
                self.assertEqual(by_key[(page.day, nxt["cell"])].nav["prev_cell"]["cell"], page.cell)
            if page.nav["prev_cell"]:
                prv = page.nav["prev_cell"]
                self.assertEqual(by_key[(page.day, prv["cell"])].nav["next_cell"]["cell"], page.cell)

    def test_day_overview_points_to_first_cell(self):
        overviews = [p for p in self.pages if p.type == "day_overview"]
        for page in overviews:
            cell_pages = page.nav["cell_pages"]
            self.assertTrue(cell_pages)
            self.assertEqual(page.nav["global_page"], 1)

    def test_same_area_days(self):
        b2 = [p for p in self.pages if p.type == "detail" and p.cell == "B2"]
        self.assertTrue(b2)
        for page in b2:
            other = 2 if page.day == 1 else 1
            self.assertIn(other, page.nav["same_area_days"])

    def test_index_matrix_matches_details(self):
        index = next(p for p in self.pages if p.type == "index")
        details = {(p.day, p.cell): p.display_no for p in self.pages if p.type == "detail"}
        for row in index.extra["matrix"]["rows"]:
            for day_key, display in row["pages"].items():
                expected = details.get((int(day_key), row["cell"]))
                self.assertEqual(display, expected)

    def test_overlays_normalized(self):
        for page in self.pages:
            if not page.cells:
                continue
            for cell in page.cells:
                self.assertGreaterEqual(cell["x"], 0)
                self.assertGreaterEqual(cell["y"], 0)
                self.assertLessEqual(cell["x"] + cell["w"], 1.000001)
                self.assertLessEqual(cell["y"] + cell["h"], 1.000001)
                self.assertIn(cell["state"], ("full", "partial"))
            for poi in page.pois:
                self.assertGreaterEqual(poi["x"], 0)
                self.assertLessEqual(poi["x"], 1)
                self.assertGreaterEqual(poi["y"], 0)
                self.assertLessEqual(poi["y"], 1)
            for seg in page.route:
                for x, y in seg["points"]:
                    self.assertGreaterEqual(x, -1e-9)
                    self.assertLessEqual(x, 1 + 1e-9)
                    self.assertGreaterEqual(y, -1e-9)
                    self.assertLessEqual(y, 1 + 1e-9)

    def test_poi_levels(self):
        global_page = next(p for p in self.pages if p.type == "global_overview")
        detail = next(p for p in self.pages if p.type == "detail")
        self.assertTrue(all(p["level"] == 1 for p in global_page.pois))
        self.assertTrue(all(p["level"] <= 2 for p in detail.pois))

    def test_crs_variant_keeps_poi_cells(self):
        # 绝对坐标会整体平移，但每个 POI 落在哪个格必须一致
        gcj = build_plan(self.park, self.trip, A4, crs_name="gcj02")
        pois = self.park.poi_map()
        for day in self.trip.trip.days:
            for pid in ("P02", "P03", "P04", "P08"):  # 取远离格边界的 POI；边界点会因整体平移换格
                lon, lat = pois[pid].lonlat
                glon, glat = wgs84_to_gcj02(lon, lat)
                self.assertEqual(
                    locate_cell(self.plan.cells, lon, lat),
                    locate_cell(gcj.cells, glon, glat),
                    f"{pid} 在两个坐标系里落入不同格",
                )
        self.assertEqual(gcj.meta["crs"], "gcj02")

    def test_ir_serializable(self):
        ir = build_ir(self.plan, FakeProvider(), A4)
        self.assertEqual(validate_ir(ir), [])
        text = json.dumps(ir, ensure_ascii=False)
        self.assertIn("全局概览", text)
        self.assertEqual(ir["meta"]["attribution"], "fake")
        self.assertEqual(len(ir["pages"]), len(self.pages))


class FakeRouter:
    source = "fake"

    def route_sequence(self, ids, coords, crs_name="wgs84"):
        out = []
        for a, b in zip(ids, ids[1:]):
            pa, pb = coords[a], coords[b]
            mid = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2 + 0.0004)
            out.append({"from": a, "to": b, "points": [pa, mid, pb], "distance": 0.0, "source": "fake"})
        return out


class TestRouting(unittest.TestCase):
    def test_polyline_route_is_clipped_and_tagged(self):
        park = load_park(ROOT / "tests" / "fixtures" / "park.yaml")
        trip = load_trip(ROOT / "tests" / "fixtures" / "trip.yaml")
        plan = build_plan(park, trip, A4, router=FakeRouter())
        self.assertEqual(plan.meta["route_source"], "fake")
        for page in plan.pages:
            for seg in page.route:
                self.assertGreaterEqual(len(seg["points"]), 2)
                for x, y in seg["points"]:
                    self.assertGreaterEqual(x, -1e-9)
                    self.assertLessEqual(x, 1 + 1e-9)
                    self.assertGreaterEqual(y, -1e-9)
                    self.assertLessEqual(y, 1 + 1e-9)


class TestValidation(unittest.TestCase):
    def test_rejects_unknown_poi(self):
        park = load_park(ROOT / "tests" / "fixtures" / "park.yaml")
        trip = load_trip(ROOT / "tests" / "fixtures" / "trip.yaml")
        trip.trip.days[0].pois.append("P99")
        with self.assertRaises(ValueError):
            validate_pair(park, trip)


if __name__ == "__main__":
    unittest.main()
