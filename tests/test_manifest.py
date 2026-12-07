"""多地点产物清单扫描器的单测。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pymupdf
import yaml

from wayfolio.manifest import build_manifests, infer_output


def _pdf(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as doc:
        doc.new_page()
        doc.save(path)


class InferOutputTest(unittest.TestCase):
    def test_vector_theme(self) -> None:
        info = infer_output(Path("vector_mediterranean_summer_plus.pdf"))
        self.assertEqual(info["basemap"], "vector")
        self.assertEqual(info["theme"], "mediterranean_summer_plus")
        self.assertEqual(info["dpi"], 150)

    def test_vector_300dpi(self) -> None:
        info = infer_output(Path("vector_mediterranean_summer_plus_300dpi.pdf"))
        self.assertEqual(info["dpi"], 300)
        self.assertEqual(info["theme"], "mediterranean_summer_plus")

    def test_vector_without_theme(self) -> None:
        info = infer_output(Path("vector_300dpi.pdf"))
        self.assertEqual(info["basemap"], "vector")
        self.assertIsNone(info["theme"])
        self.assertEqual(info["dpi"], 300)

    def test_osm_variants(self) -> None:
        self.assertEqual(infer_output(Path("osm-full-all.pdf"))["labels"], "all")
        self.assertEqual(infer_output(Path("osm-full-all.pdf"))["basemap"], "osm-full")
        self.assertEqual(infer_output(Path("osm_en.pdf"))["lang"], "en")
        self.assertEqual(infer_output(Path("osm-hot.pdf"))["basemap"], "osm-hot")

    def test_amap_basemap_only(self) -> None:
        info = infer_output(Path("amap_basemap.pdf"))
        self.assertTrue(info["basemap_only"])
        self.assertEqual(info["basemap"], "amap")

    def test_amap_en(self) -> None:
        info = infer_output(Path("amap-en.pdf"))
        self.assertEqual(info["basemap"], "amap-en")
        self.assertEqual(info["lang"], "en")


class BuildManifestsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.out = self.root / "out"
        self.place = self.out / "Beijing/Haidian/Test"
        _pdf(self.place / "a3/vector_paper_ink.pdf")
        _pdf(self.place / "a3/osm_en.pdf")
        _pdf(self.place / "a3/archive/old.pdf")
        _pdf(self.place / "a0/amap.pdf")
        report = {
            "version": 1,
            "edition": "a3",
            "items": [
                {
                    "basemap": "vector",
                    "dpi": 300,
                    "theme": "paper_ink",
                    "status": "ok",
                    "pdf": "out/Beijing/Haidian/Test/a3/vector_paper_ink.pdf",
                    "pages": 1,
                    "size_mb": 0.1,
                    "verify": "pass",
                    "duration_s": 1.2,
                }
            ],
        }
        (self.place / "a3/build-report-a3.yaml").write_text(
            yaml.safe_dump(report, allow_unicode=True), encoding="utf-8"
        )
        self.meta = {"beijing/haidian/test": {"name": "测试公园", "place_dir": "data/Beijing/Haidian/Test"}}

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_writes_per_place_and_index(self) -> None:
        manifest = build_manifests(self.out, self.meta)
        self.assertEqual(list(manifest["places"]), ["beijing/haidian/test"])
        index = manifest["places"]["beijing/haidian/test"]
        self.assertEqual(index["name"], "测试公园")
        self.assertEqual(index["outputs"], 3)  # archive 被跳过
        self.assertEqual(index["papers"], ["a0", "a3"])

        place_doc = yaml.safe_load((self.place / "manifest.yaml").read_text(encoding="utf-8"))
        self.assertEqual(place_doc["place"], "beijing/haidian/test")
        self.assertEqual(len(place_doc["outputs"]), 3)
        by_name = {Path(item["path"]).name: item for item in place_doc["outputs"]}

        reported = by_name["vector_paper_ink.pdf"]
        self.assertEqual(reported["dpi"], 300)
        self.assertEqual(reported["verify"], "pass")
        self.assertEqual(reported["source"], "build-report-a3.yaml")

        inferred = by_name["osm_en.pdf"]
        self.assertEqual(inferred["lang"], "en")
        self.assertEqual(inferred["source"], "filename")

        self.assertEqual((self.out / "manifest.yaml").exists(), True)

    def test_no_pdfs(self) -> None:
        empty = self.root / "empty-out"
        empty.mkdir()
        manifest = build_manifests(empty, {})
        self.assertEqual(manifest["places"], {})


if __name__ == "__main__":
    unittest.main()
