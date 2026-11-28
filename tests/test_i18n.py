"""中英文案与输出命名的单测。"""

import re
import unittest
from pathlib import Path

from wayfolio.basemap import HOT_URL, OsmProvider
from wayfolio.cli import output_name, resolve_lang
from wayfolio.grid import A4, A0
from wayfolio.i18n import build_i18n, finalize
from wayfolio.models import load_park, load_trip, validate_pair
from wayfolio.planner import build_plan, build_poster_plan
from wayfolio.postprocess import build_toc

ROOT = Path(__file__).resolve().parents[1]
HAN = re.compile(r"[\u4e00-\u9fff]")


def _all_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _all_strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _all_strings(item)


class TestI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.park = load_park(ROOT / "tests" / "fixtures" / "park.yaml")
        cls.trip = load_trip(ROOT / "tests" / "fixtures" / "trip.yaml")
        validate_pair(cls.park, cls.trip)
        cls.en = build_plan(cls.park, cls.trip, A4, lang="en")
        cls.zh = build_plan(cls.park, cls.trip, A4, lang="zh")

    def test_english_meta_and_titles(self):
        self.assertEqual(self.en.meta["lang"], "en")
        self.assertEqual(self.en.meta["park"], "Fixture Park")
        self.assertEqual(self.en.pages[0].title, "Fixture Park")
        detail_titles = [p.title for p in self.en.pages if p.type == "detail"]
        self.assertTrue(all(HAN.search(t) is None for t in detail_titles))
        day = next(p for p in self.en.pages if p.type == "day_overview")
        self.assertEqual(day.title, "Day 1 Overview")
        self.assertTrue(day.extra["subtitle"].startswith("East Gate"))

    def test_english_copy_has_no_han(self):
        for text in _all_strings(self.en.meta["i18n"]):
            self.assertIsNone(HAN.search(text), f"英文文案混入汉字：{text}")
        tasks = self.en.meta["i18n"]["manual"]["tasks"]
        self.assertEqual(len(tasks), 10)
        self.assertTrue(all(len(task) == 2 and task[0] and task[1] for task in tasks))

    def test_chinese_copy_stays_chinese(self):
        self.assertEqual(self.zh.meta["lang"], "zh")
        self.assertEqual(self.zh.pages[0].title, "Fixture Park")
        self.assertIn("页正文", self.zh.meta["i18n"]["cover"]["body_pages"])
        self.assertIn("使用说明", [p.title for p in self.zh.pages if p.type == "manual"])

    def test_attribution_filled(self):
        i18n = build_i18n(
            "en",
            days=2,
            cols=["A", "B", "C"],
            rows=[1, 2, 3],
            body_pages=17,
            generated_at="2026-11-23T00:00:00+00:00",
        )
        finalize(i18n, "© OpenStreetMap contributors")
        self.assertNotIn("{attribution}", i18n["manual"]["credits"])
        self.assertIn("© OpenStreetMap contributors", i18n["manual"]["credits"])

    def test_all_labels_mode(self):
        poster = build_poster_plan(self.park, self.trip, A0, lang="zh", labels="all")
        ids = {q["id"] for q in poster.pages[0].pois}
        visible = {p.id for p in self.park.pois if p.show_icon or p.show_label}
        self.assertEqual(ids, visible)
        self.assertIn("P09", ids)
        self.assertIn("P11", ids)
        self.assertEqual(poster.meta["labels"], "all")

    def test_poster_english(self):
        poster = build_poster_plan(self.park, self.trip, A0, lang="en")
        self.assertEqual(poster.meta["lang"], "en")
        self.assertEqual(poster.pages[0].title, "Fixture Park")
        self.assertIn("3×3 grid", poster.meta["i18n"]["poster"]["notes"])
        self.assertEqual(poster.meta["i18n"]["toc"]["poster"], "Wall map")

    def test_toc_uses_ir_titles(self):
        toc = build_toc(
            {
                "meta": {"park": "Fixture Park", "i18n": {"toc": {"poster": "Wall map"}}},
                "pages": [
                    {"type": "global_overview", "title": "Global Overview", "page_no": 3},
                    {"type": "index", "title": "Index", "page_no": 18},
                    {"type": "manual", "title": "Manual", "page_no": 19},
                    {"type": "poster", "title": "Fixture Park", "page_no": 1},
                ],
            }
        )
        self.assertEqual(
            toc,
            [
                [1, "Global Overview", 3],
                [1, "Index", 18],
                [1, "Manual", 19],
                [1, "Wall map", 1],
            ],
        )


class TestNaming(unittest.TestCase):
    def test_resolve_lang(self):
        self.assertEqual(resolve_lang("amap-en", "auto"), "en")
        self.assertEqual(resolve_lang("osm", "auto"), "zh")
        self.assertEqual(resolve_lang("osm", "en"), "en")
        self.assertEqual(resolve_lang("amap", "zh"), "zh")
        with self.assertRaises(ValueError):
            resolve_lang("osm", "fr")

    def test_output_name(self):
        self.assertEqual(output_name("zizhuyuan", "A4", "amap-en", "en"), "zizhuyuan_a4_amap-en.pdf")
        self.assertEqual(output_name("zizhuyuan", "A4", "osm", "en"), "zizhuyuan_a4_osm_en.pdf")
        self.assertEqual(output_name("zizhuyuan", "A4", "osm", "zh"), "zizhuyuan_a4_osm.pdf")
        self.assertEqual(output_name("zizhuyuan", "A0", "amap-en", "en"), "zizhuyuan_a0_amap-en.pdf")
        self.assertEqual(output_name("zizhuyuan", "A0", "osm-hot", "zh"), "zizhuyuan_a0_osm-hot.pdf")
        self.assertEqual(output_name("zizhuyuan", "A0", "osm-hot", "en"), "zizhuyuan_a0_osm-hot_en.pdf")
        self.assertEqual(output_name("zizhuyuan", "A4", "osm-full", "zh"), "zizhuyuan_a4_osm-full.pdf")

    def test_osm_hot_provider(self):
        provider = OsmProvider(
            url=HOT_URL,
            name="osm-hot",
            cache_key="hot",
            attribution="© OpenStreetMap contributors · HOT style",
            max_zoom=18,
            timeout=12,
            shards="abc",
            workers=2,
        )
        self.assertEqual(provider.name, "osm-hot")
        self.assertEqual(provider.style, "hot")
        self.assertIn("HOT", provider.attribution)
        self.assertEqual(provider.max_zoom, 18)
        self.assertEqual(provider.shards, "abc")
        self.assertEqual(provider.workers, 2)
        self.assertEqual(resolve_lang("osm-hot", "auto"), "zh")


if __name__ == "__main__":
    unittest.main()
