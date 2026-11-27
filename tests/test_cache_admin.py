"""渲染缓存 manifest / prune 单测。"""

from __future__ import annotations

import json
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

from wayfolio.cache_admin import (
    RenderEntry,
    plan_prune,
    prune_render_cache,
    scan_render_cache,
    write_render_manifest,
)


def _iso(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def _make_render(
    root: Path,
    key: str,
    *,
    size: int = 100,
    age_s: float = 60,
    bbox: list[float] | None = None,
    px: list[int] | None = None,
    manifest: bool = True,
) -> Path:
    directory = root / key
    directory.mkdir()
    (directory / "basemap.png").write_bytes(b"x" * size)
    if manifest:
        now = time.time()
        data = {
            "kind": "vector-basemap",
            "key": key,
            "bbox": bbox or [116.30, 39.90, 116.31, 39.91],
            "px": px or [100, 100],
            "dpi": 150,
            "theme": "test",
            "source": {},
            "created_at": _iso(now - age_s - 10),
            "last_used": _iso(now - age_s),
        }
        (directory / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
    return directory


class TestCacheAdmin(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "vector"
        self.root.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_manifest_and_scan(self) -> None:
        directory = _make_render(self.root, "a", size=123, bbox=[116.3, 39.9, 116.4, 40.0])
        path = write_render_manifest(
            directory,
            key="a",
            bbox=[116.3, 39.9, 116.4, 40.0],
            px=[200, 100],
            dpi=150,
            theme="mediterranean",
            source={"mode": "pack"},
        )
        first = json.loads(path.read_text(encoding="utf-8"))
        time.sleep(0.01)
        write_render_manifest(
            directory,
            key="a",
            bbox=[116.3, 39.9, 116.4, 40.0],
            px=[200, 100],
            dpi=150,
            theme="midnight",
            source={"mode": "pack"},
        )
        second = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(first["created_at"], second["created_at"])
        self.assertEqual(second["theme"], "midnight")
        self.assertNotEqual(first["last_used"], second["last_used"])

        entries = scan_render_cache(self.root)
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry.key, "a")
        self.assertTrue(entry.has_manifest)
        self.assertEqual(entry.bbox, (116.3, 39.9, 116.4, 40.0))
        self.assertEqual(entry.px, (200, 100))

    def test_scan_ignores_non_render_dirs(self) -> None:
        (self.root / "no-png").mkdir()
        (self.root / "file.txt").write_text("x", encoding="utf-8")
        _make_render(self.root, "ok")
        entries = scan_render_cache(self.root)
        self.assertEqual([entry.key for entry in entries], ["ok"])

    def test_keep_per_group_and_protection(self) -> None:
        now = time.time() + 1
        bbox = [116.30, 39.90, 116.31, 39.91]
        _make_render(self.root, "a-new", age_s=0, bbox=bbox)
        _make_render(self.root, "a-mid", age_s=120, bbox=bbox)
        _make_render(self.root, "a-old", age_s=240, bbox=bbox)
        _make_render(self.root, "b-new", age_s=0, bbox=[116.32, 39.92, 116.33, 39.93])
        entries = scan_render_cache(self.root)
        plan = plan_prune(entries, keep_per_group=2, protect_minutes=0, now=now)
        deleted = {entry.key for entry in plan.delete}
        self.assertIn("a-old", deleted)
        self.assertNotIn("a-mid", deleted)
        self.assertNotIn("b-new", deleted)
        self.assertEqual(plan.keep_per_group, 2)

    def test_size_cap_deletes_oldest_beyond_keep(self) -> None:
        now = time.time() + 1
        for index, age in enumerate((0, 60, 120)):
            _make_render(
                self.root,
                f"k{index}",
                size=1000,
                age_s=age,
                bbox=[116.30 + index * 0.01, 39.90, 116.31 + index * 0.01, 39.91],
            )
        entries = scan_render_cache(self.root)
        largest = max(entry.size for entry in entries)
        plan = plan_prune(
            entries, keep_per_group=3, max_bytes=2 * largest + 1, protect_minutes=0, now=now
        )
        self.assertEqual(len(plan.delete), 1)
        self.assertEqual(plan.delete[0].key, "k2")
        self.assertLessEqual(plan.after_bytes, 2 * largest + 1)

    def test_protected_survives_cap(self) -> None:
        now = time.time() + 1
        _make_render(self.root, "recent", age_s=30, bbox=[116.30, 39.90, 116.31, 39.91])
        _make_render(self.root, "older", age_s=900, bbox=[116.32, 39.90, 116.33, 39.91])
        entries = scan_render_cache(self.root)
        plan = plan_prune(
            entries, keep_per_group=1, max_bytes=0, protect_minutes=10, now=now
        )
        self.assertEqual([item.key for item in plan.protected], ["recent"])
        self.assertNotIn("recent", [item.key for item in plan.delete])
        self.assertIn("older", [item.key for item in plan.delete])

    def test_prune_dry_run_and_real(self) -> None:
        _make_render(self.root, "keep", age_s=0, bbox=[116.30, 39.90, 116.31, 39.91])
        _make_render(self.root, "drop", age_s=300, bbox=[116.30, 39.90, 116.31, 39.91])
        entries = scan_render_cache(self.root)
        plan = plan_prune(entries, keep_per_group=1, protect_minutes=0)

        dry = prune_render_cache(plan, self.root, dry_run=True)
        self.assertEqual(len(dry.deleted), 1)
        self.assertTrue((self.root / "drop" / "basemap.png").exists())

        real = prune_render_cache(plan, self.root, dry_run=False)
        self.assertEqual(len(real.deleted), 1)
        self.assertFalse((self.root / "drop").exists())
        self.assertTrue((self.root / "keep" / "basemap.png").exists())

    def test_prune_refuses_outside_root(self) -> None:
        outside = Path(self._tmp.name) / "outside"
        outside.mkdir()
        (outside / "basemap.png").write_bytes(b"x")
        entry = RenderEntry(
            dir=outside,
            key="outside",
            size=1,
            last_used=time.time(),
            bbox=None,
            px=None,
            theme=None,
            has_manifest=False,
        )
        plan = plan_prune([entry], keep_per_group=1, protect_minutes=0)
        # keep=1 会保留它，手工构造一个要删的 plan。
        plan.delete = [entry]
        plan.keep = []
        result = prune_render_cache(plan, self.root, dry_run=False)
        self.assertTrue(result.errors)
        self.assertTrue((outside / "basemap.png").exists())


if __name__ == "__main__":
    unittest.main()
