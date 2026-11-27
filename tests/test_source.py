"""源数据区域包单测：不依赖外部硬盘。"""

from __future__ import annotations

import json
import tempfile
import unittest
import warnings
from pathlib import Path

import geopandas as gpd
import pandas as pd
import yaml
from shapely.geometry import LineString, Polygon

from wayfolio.basemap.vector import VectorProvider
from wayfolio.crs import BBox
from wayfolio.source import (
    SourcePack,
    SourcePackError,
    build_region,
    check_region,
    load_regions,
    resolve_region,
    source_tag_for_config,
    status_all,
)

warnings.filterwarnings("ignore", category=RuntimeWarning)


class TestSourcePack(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.roads_path = self.root / "roads.gpkg"
        self.water_path = self.root / "water.gpkg"
        roads = gpd.GeoDataFrame(
            {
                "name": ["A", "B"],
                "highway": ["primary", "residential"],
                "layer": [0, -1],
            },
            # 故意让 A 在东、B 在西：FlatGeobuf 的 Hilbert 顺序会先读 B，
            # 源包必须用 __wayfolio_order 还原成 GPKG 的 A、B 顺序。
            geometry=[
                LineString([(116.315, 39.940), (116.320, 39.945)]),
                LineString([(116.300, 39.930), (116.305, 39.935)]),
            ],
            crs="EPSG:4326",
        )
        water = gpd.GeoDataFrame(
            {"name": ["W"], "water": ["lake"]},
            geometry=[
                Polygon(
                    [
                        (116.300, 39.930),
                        (116.305, 39.930),
                        (116.305, 39.935),
                        (116.300, 39.930),
                    ]
                )
            ],
            crs="EPSG:4326",
        )
        roads.to_file(self.roads_path, layer="roads", driver="GPKG")
        water.to_file(self.water_path, layer="water", driver="GPKG")
        self.regions_path = self.root / "regions.yaml"
        self.regions_path.write_text(
            yaml.safe_dump(
                {
                    "version": 1,
                    "regions": {
                        "test": {"bbox": [116.29, 39.92, 116.33, 39.95]},
                        "other": {"bbox": [117.0, 40.0, 117.1, 40.1]},
                    },
                }
            ),
            encoding="utf-8",
        )
        self.cache_dir = self.root / "sources"
        self.cfg = {
            "datasets": {
                "roads": {"path": str(self.roads_path), "layer": "roads"},
                "water": {"path": str(self.water_path), "layer": "water"},
            },
            "renderer": {"dpi": 150},
        }
        self.page_bbox = (116.300, 39.930, 116.320, 39.945)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _build(self, refresh: bool = False):
        return build_region(
            "test",
            self.cfg,
            regions_path=self.regions_path,
            cache_dir=self.cache_dir,
            refresh=refresh,
        )

    def test_build_and_read(self) -> None:
        result = self._build()
        self.assertFalse(result.reused)
        self.assertGreater(result.size_bytes, 0)
        self.assertTrue((result.dir / "manifest.json").exists())
        self.assertTrue((self.cache_dir / "test" / "current").is_symlink())

        pack = SourcePack.find(
            self.page_bbox, regions_path=self.regions_path, cache_dir=self.cache_dir
        )
        self.assertIsNotNone(pack)
        assert pack is not None
        self.assertEqual(pack.region.name, "test")
        roads = pack.read("roads", self.page_bbox)
        water = pack.read("water", self.page_bbox)
        self.assertEqual(len(roads), 2)
        self.assertEqual(len(water), 1)
        self.assertIn("highway", roads.columns)
        self.assertNotIn("__wayfolio_order", roads.columns)
        self.assertEqual(roads.iloc[0]["name"], "A")

    def test_idempotent(self) -> None:
        first = self._build()
        second = self._build()
        self.assertTrue(second.reused)
        self.assertEqual(first.dir, second.dir)

    def test_stale_and_refresh(self) -> None:
        self._build()
        ok = check_region(
            "test", self.cfg, regions_path=self.regions_path, cache_dir=self.cache_dir
        )
        self.assertEqual(ok["status"], "ok")

        roads = gpd.read_file(self.roads_path, layer="roads")
        extra = gpd.GeoDataFrame(
            {"name": ["C"], "highway": ["service"], "layer": [0]},
            geometry=[LineString([(116.301, 39.931), (116.302, 39.932)])],
            crs="EPSG:4326",
        )
        pd.concat([roads, extra], ignore_index=True).to_file(
            self.roads_path, layer="roads", driver="GPKG"
        )

        stale = check_region(
            "test", self.cfg, regions_path=self.regions_path, cache_dir=self.cache_dir
        )
        self.assertEqual(stale["status"], "stale")
        self.assertIn("roads", [item[0] for item in stale["stale"]])

        rebuilt = self._build()
        self.assertFalse(rebuilt.reused)
        self.assertNotEqual(rebuilt.dir, stale["pack"].dir)
        pack = SourcePack.find(
            self.page_bbox, regions_path=self.regions_path, cache_dir=self.cache_dir
        )
        assert pack is not None
        self.assertEqual(len(pack.read("roads", self.page_bbox)), 3)
        # 旧代还在，current 指向新代。
        self.assertEqual(len(list((self.cache_dir / "test").glob("gen-*"))), 2)

    def test_source_tag_tracks_gpkg(self) -> None:
        before = source_tag_for_config(self.cfg)
        roads = gpd.read_file(self.roads_path, layer="roads")
        extra = gpd.GeoDataFrame(
            {"name": ["D"], "highway": ["path"], "layer": [0]},
            geometry=[LineString([(116.303, 39.933), (116.304, 39.934)])],
            crs="EPSG:4326",
        )
        pd.concat([roads, extra], ignore_index=True).to_file(
            self.roads_path, layer="roads", driver="GPKG"
        )
        after = source_tag_for_config(self.cfg)
        self.assertNotEqual(before, after)

    def test_failed_refresh_keeps_current(self) -> None:
        first = self._build()
        broken = json.loads(json.dumps(self.cfg))
        broken["datasets"]["roads"]["path"] = str(self.root / "missing.gpkg")
        with self.assertRaises(SourcePackError):
            build_region(
                "test",
                broken,
                regions_path=self.regions_path,
                cache_dir=self.cache_dir,
                refresh=True,
            )
        pack = SourcePack.find(
            self.page_bbox, regions_path=self.regions_path, cache_dir=self.cache_dir
        )
        assert pack is not None
        self.assertEqual(pack.dir, first.dir)

    def test_missing_and_unknown(self) -> None:
        self.assertIsNone(
            SourcePack.find((117.0, 40.0, 117.05, 40.05), regions_path=self.regions_path, cache_dir=self.cache_dir)
        )
        with self.assertRaises(SourcePackError):
            self._build_unknown()
        missing = check_region(
            "test", self.cfg, regions_path=self.regions_path, cache_dir=self.cache_dir
        )
        self.assertEqual(missing["status"], "missing")

    def _build_unknown(self):
        return build_region(
            "nope",
            self.cfg,
            regions_path=self.regions_path,
            cache_dir=self.cache_dir,
        )

    def test_load_regions_and_resolve(self) -> None:
        regions = load_regions(self.regions_path)
        self.assertEqual(set(regions), {"test", "other"})
        self.assertEqual(resolve_region(self.page_bbox, regions).name, "test")  # type: ignore[union-attr]
        self.assertIsNone(resolve_region((116.0, 39.0, 116.1, 39.1), regions))


    def test_provider_strict_pack_mode(self) -> None:
        cfg_path = self.root / "vector.yaml"
        cfg = {
            "version": 1,
            "datasets": {
                "roads": {"path": str(self.root / "missing-roads.gpkg"), "layer": "roads"},
            },
            "renderer": {"dpi": 150},
            "cache": {"dir": str(self.root / "vector-cache")},
            "source": {
                "regions": str(self.regions_path),
                "cache_dir": str(self.cache_dir),
                "mode": "pack",
            },
        }
        cfg_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
        provider = VectorProvider(config_path=cfg_path)
        with self.assertRaises(RuntimeError):
            provider.fetch(BBox(116.300, 39.930, 116.320, 39.945), (300, 200), 150)

    def test_provider_rejects_bad_mode(self) -> None:
        cfg_path = self.root / "vector-bad.yaml"
        cfg = {
            "version": 1,
            "datasets": {"roads": {"path": str(self.roads_path), "layer": "roads"}},
            "renderer": {"dpi": 150},
            "source": {"mode": "bogus"},
        }
        cfg_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
        with self.assertRaises(ValueError):
            VectorProvider(config_path=cfg_path)

    def test_status_all(self) -> None:
        self._build()
        rows = status_all(
            self.cfg, regions_path=self.regions_path, cache_dir=self.cache_dir
        )
        by_name = {row["region"]: row for row in rows}
        self.assertEqual(by_name["test"]["status"], "ok")
        self.assertEqual(by_name["test"]["datasets"], 2)
        self.assertEqual(by_name["other"]["status"], "missing")


if __name__ == "__main__":
    unittest.main()
