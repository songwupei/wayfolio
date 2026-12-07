"""edition 配置与 build-set 的回归测试。"""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf
import yaml

from wayfolio.build_set import (
    Edition,
    EditionError,
    EditionItem,
    load_editions,
    run_edition,
)

PLACE = "beijing/haidian/yuyuantan"


def _make_pdf(path: Path, pages: int = 1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as doc:
        for _ in range(pages):
            doc.new_page()
        doc.save(path)


def _runner(out_root: Path, fail: set[str] | None = None):
    fail = fail or set()

    def run(cmd, cwd):
        args = list(cmd)
        basemap = args[args.index("--basemap") + 1]
        dpi = int(args[args.index("--dpi") + 1])
        paper = args[args.index("--paper") + 1]
        theme = args[args.index("--theme") + 1] if "--theme" in args else None
        name = basemap + (f"_{theme}" if theme else "")
        if dpi != 150:
            name += f"_{dpi}dpi"
        pdf = out_root / "Beijing" / "Haidian" / "Yuyuantan" / paper / f"{name}.pdf"
        if basemap in fail:
            return subprocess.CompletedProcess(cmd, 1, "", f"{basemap} failed")
        _make_pdf(pdf)
        return subprocess.CompletedProcess(
            cmd, 0, f"已生成 {pdf}：1 页\nverify：全部通过\n", ""
        )

    return run


class EditionConfigTests(unittest.TestCase):
    def test_load_default_and_items(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "editions.yaml"
            path.write_text(
                """version: 1
default: a3
editions:
  a3:
    paper: a3
    items:
      - {basemap: vector, dpi: 150, theme: mediterranean_summer_plus, required: true}
      - {basemap: osm, dpi: 150}
""",
                encoding="utf-8",
            )
            default, editions = load_editions(path)
        self.assertEqual(default, "a3")
        self.assertEqual(editions["a3"].paper, "a3")
        self.assertEqual(editions["a3"].items[0].theme, "mediterranean_summer_plus")
        self.assertTrue(editions["a3"].items[0].required)
        self.assertFalse(editions["a3"].items[1].required)

    def test_theme_only_for_vector(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "editions.yaml"
            path.write_text(
                """version: 1
editions:
  a3:
    paper: a3
    items:
      - {basemap: osm, theme: mediterranean_summer_plus}
""",
                encoding="utf-8",
            )
            with self.assertRaises(EditionError):
                load_editions(path)

    def test_unknown_paper(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "editions.yaml"
            path.write_text(
                "version: 1\neditions:\n  x:\n    paper: a2\n    items:\n      - {basemap: vector}\n",
                encoding="utf-8",
            )
            with self.assertRaises(EditionError):
                load_editions(path)


class BuildSetRunTests(unittest.TestCase):
    def _edition(self):
        return Edition(
            "a3",
            "a3",
            (
                EditionItem("vector", 150, theme="mediterranean_summer_plus", required=True),
                EditionItem("osm", 150),
                EditionItem("amap", 150),
            ),
        )

    def test_optional_failure_keeps_going_and_reports(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            code = run_edition(
                self._edition(),
                PLACE,
                out_root=out,
                runner=_runner(out, fail={"amap"}),
            )
            report_path = out / "Beijing" / "Haidian" / "Yuyuantan" / "a3" / "build-report-a3.yaml"
            data = yaml.safe_load(report_path.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(data["summary"]["ok"], 2)
        self.assertEqual(data["summary"]["failed"], 1)
        self.assertEqual(data["summary"]["required_failed"], 0)
        statuses = {item["basemap"]: item["status"] for item in data["items"]}
        self.assertEqual(statuses, {"vector": "ok", "osm": "ok", "amap": "failed"})

    def test_strict_fails_on_optional(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            code = run_edition(
                self._edition(),
                PLACE,
                out_root=out,
                runner=_runner(out, fail={"amap"}),
                strict=True,
            )
        self.assertEqual(code, 1)

    def test_required_failure_fails(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            code = run_edition(
                self._edition(),
                PLACE,
                out_root=out,
                runner=_runner(out, fail={"vector"}),
            )
        self.assertEqual(code, 1)

    def test_only_writes_separate_report(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            code = run_edition(
                self._edition(), PLACE, out_root=out, only="osm", runner=_runner(out)
            )
            base = out / "Beijing" / "Haidian" / "Yuyuantan" / "a3"
            self.assertEqual(code, 0)
            self.assertFalse((base / "build-report-a3.yaml").exists())
            self.assertTrue((base / "build-report-a3-osm.yaml").exists())

    def test_dry_run_writes_no_report(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            code = run_edition(self._edition(), PLACE, out_root=out, dry_run=True)
            base = out / "Beijing" / "Haidian" / "Yuyuantan" / "a3"
            self.assertEqual(code, 0)
            self.assertFalse((base / "build-report-a3.yaml").exists())


if __name__ == "__main__":
    unittest.main()
