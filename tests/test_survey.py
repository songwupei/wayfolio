"""surveys/ 合并规则的单测。"""

from __future__ import annotations

import tempfile
import unittest
import warnings
from pathlib import Path

import yaml

from wayfolio.models import load_park
from wayfolio.survey import SurveyError, merge_pois, redact_for_public

BBOX = [116.30, 39.93, 116.33, 39.95]


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _place(pois: list[dict]) -> dict:
    return {"park": {"name": "测试公园", "bbox": BBOX}, "pois": pois}


def _poi(pid: str, name: str, lon: float = 116.315, lat: float = 39.940, **extra) -> dict:
    data = {"id": pid, "name": name, "lonlat": [lon, lat]}
    data.update(extra)
    return data


def _survey(candidates: list[dict], survey_id: str = "2026-12-06_test") -> dict:
    return {
        "schema": "wayfolio/survey@1",
        "id": survey_id,
        "place": "test/park",
        "candidates": candidates,
    }


class SurveyMergeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.place = self.dir / "place.yaml"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _merge(self, place_pois: list[dict], candidates: list[dict]):
        _write(self.place, _place(place_pois))
        _write(self.dir / "surveys" / "2026-12-06_test.yaml", _survey(candidates))
        return merge_pois(self.dir, place_pois)

    def test_candidate_becomes_poi(self) -> None:
        merged, notes = self._merge([_poi("P01", "东门")], [_poi("P50", "荷花渡", level=2)])
        self.assertEqual(notes, [])
        self.assertEqual([p["id"] for p in merged], ["P01", "P50"])
        self.assertEqual(merged[1]["level"], 2)
        self.assertIn("gcj", merged[1])

    def test_place_wins_on_same_id(self) -> None:
        merged, _ = self._merge(
            [_poi("P01", "东门", level=1)],
            [_poi("P01", "西门", level=3)],
        )
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["name"], "东门")

    def test_level_one_downgraded(self) -> None:
        merged, notes = self._merge([_poi("P01", "东门")], [_poi("P50", "北门", level=1)])
        self.assertEqual(merged[1]["level"], 2)
        self.assertTrue(any("level 1" in note for note in notes))

    def test_same_name_nearby_merges_names(self) -> None:
        merged, notes = self._merge(
            [_poi("P02", "荷花池", lon=116.315, lat=39.940)],
            [_poi("P50", "荷花池", lon=116.31504, lat=39.940, name_en="Lotus Pond")],
        )
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["id"], "P02")
        self.assertEqual(merged[0]["name_en"], "Lotus Pond")
        self.assertIn("Lotus Pond", merged[0]["aliases"])
        self.assertTrue(any("同名且相距" in note for note in notes))

    def test_same_name_far_apart_is_kept(self) -> None:
        merged, notes = self._merge(
            [_poi("P02", "荷花池", lon=116.300, lat=39.930)],
            [_poi("P50", "荷花池", lon=116.320, lat=39.948)],
        )
        self.assertEqual(len(merged), 2)
        self.assertEqual(notes, [])

    def test_missing_id_is_an_error(self) -> None:
        candidate = _poi("P50", "无名点")
        candidate.pop("id")
        with self.assertRaisesRegex(SurveyError, "缺少 id"):
            self._merge([_poi("P01", "东门")], [candidate])

    def test_duplicate_ids_across_surveys(self) -> None:
        _write(self.place, _place([_poi("P01", "东门")]))
        cand = _poi("P50", "荷花渡")
        _write(self.dir / "surveys" / "a.yaml", _survey([cand], "a"))
        _write(self.dir / "surveys" / "b.yaml", _survey([cand], "b"))
        with self.assertRaisesRegex(SurveyError, "重复"):
            merge_pois(self.dir, [_poi("P01", "东门")])

    def test_bad_schema_is_an_error(self) -> None:
        _write(self.place, _place([_poi("P01", "东门")]))
        bad = _survey([])
        bad["schema"] = "wayfolio/survey@0"
        _write(self.dir / "surveys" / "bad.yaml", bad)
        with self.assertRaisesRegex(SurveyError, "schema"):
            merge_pois(self.dir, [_poi("P01", "东门")])

    def test_load_park_merges_surveys(self) -> None:
        _write(self.place, _place([_poi("P01", "东门")]))
        _write(self.dir / "surveys" / "2026-12-06_test.yaml", _survey([_poi("P50", "荷花渡")]))
        with warnings.catch_warnings(record=True):
            park = load_park(self.place)
        self.assertEqual([p.id for p in park.pois], ["P01", "P50"])

    def test_load_park_without_surveys_dir(self) -> None:
        _write(self.place, _place([_poi("P01", "东门")]))
        park = load_park(self.place)
        self.assertEqual([p.id for p in park.pois], ["P01"])


class PublicRedactionTest(unittest.TestCase):
    def test_redacts_when_not_publishable(self) -> None:
        doc = {
            "schema": "wayfolio/survey@1",
            "id": "x",
            "source": {"path": "/home/u/原图.heic", "sha256": "abc", "exif": {"make": "HUAWEI"}},
            "artifacts": [{"file": "thumb.jpg"}],
            "publish": {"can_publish": False},
        }
        out = redact_for_public(doc)
        self.assertNotIn("path", out["source"])
        self.assertNotIn("exif", out["source"])
        self.assertNotIn("artifacts", out)
        self.assertTrue(out["source"]["redacted"])
        # 输入不被修改
        self.assertIn("path", doc["source"])

    def test_keeps_publishable_doc(self) -> None:
        doc = {"source": {"path": "/tmp/x"}, "publish": {"can_publish": True}}
        self.assertIs(redact_for_public(doc), doc)


if __name__ == "__main__":
    unittest.main()
