"""编辑器 schema / patch 单测。"""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import ValidationError

from wayfolio.editor.patch import Docs, apply_patches, save_patches
from wayfolio.editor.schema import check_patch_path


def raw_docs():
    return {
        "layout": {
            "version": 1,
            "fonts": {"title": ["LXGW WenKai"]},
            "papers": {
                "a3": {
                    "title": {"size_pt": 54},
                    "card": {
                        "anchor": "top-left",
                        "x_mm": 10,
                        "y_mm": 3,
                        "width_mm": 116.3,
                        "opacity": 0.7,
                        "padding_mm": {"top": 3.4, "right": 3.4, "bottom": 3.4, "left": 3.4},
                        "gap": {"title_rule_pt": 11},
                    },
                    "legend": {"anchor": "bottom-left", "x_mm": 32, "y_mm": 18},
                    "footer": {"anchor": "bottom-center", "x_mm": 0, "y_mm": 1.7},
                    "attribution": {"anchor": "bottom-right", "x_mm": 3.4, "y_mm": 6.2},
                },
            },
        },
        "card": {"title": {"show": True, "text": "紫竹院公园"}},
        "footer": {"show": False, "lines": ["a", "b"]},
        "legend": {"show": True},
        "theme": {"version": 1, "palette": {}},
        "labels": {"version": 1, "labels": {}, "poi_labels": {}, "roads": [], "transit": []},
        "display": {"version": 1, "display": {"a3": {}, "a0": {}}},
    }


class PatchTests(unittest.TestCase):
    def test_apply_nested_patches(self):
        out = apply_patches(raw_docs(), [
            {"path": "/layout/papers/a3/card/x_mm", "value": 25.5},
            {"path": "/card/title/text", "value": "新标题"},
            {"path": "/footer/show", "value": True},
        ])
        self.assertEqual(out["layout"]["papers"]["a3"]["card"]["x_mm"], 25.5)
        self.assertEqual(out["card"]["title"]["text"], "新标题")
        self.assertTrue(out["footer"]["show"])
        # 原对象不被修改
        self.assertEqual(raw_docs()["layout"]["papers"]["a3"]["card"]["x_mm"], 10)

    def test_invalid_anchor_rejected(self):
        with self.assertRaises(ValidationError):
            apply_patches(raw_docs(), [
                {"path": "/layout/papers/a3/card/anchor", "value": "middle"},
            ])

    def test_invalid_namespace(self):
        with self.assertRaises(ValueError):
            check_patch_path("/poster/title")

    def test_version_is_readonly(self):
        with self.assertRaises(ValueError):
            check_patch_path("/layout/version")

    def test_theme_override_save_creates_file(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "theme_override.yaml"
            docs = Docs(place=None, raw=raw_docs(), files={"theme": path})  # type: ignore[arg-type]
            changes = save_patches(docs, [
                {"path": "/theme/palette/accent", "value": "#BB3E03"},
            ])
            text = path.read_text(encoding="utf-8")
            self.assertIn("version: 1", text)
            self.assertIn("accent: '#BB3E03'", text)
            self.assertEqual(len(changes), 1)

    def test_invalid_theme_color(self):
        with self.assertRaises(ValidationError):
            apply_patches(raw_docs(), [
                {"path": "/theme/palette/accent", "value": "red"},
            ])

    def test_labels_override_save_creates_file(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "labels_override.yaml"
            docs = Docs(place=None, raw=raw_docs(), files={"labels": path})  # type: ignore[arg-type]
            changes = save_patches(docs, [
                {"path": "/labels/labels/L-WATER-001/lonlat", "value": [116.31, 39.94]},
                {"path": "/labels/labels/L-WATER-001/text", "value": "北小湖"},
            ])
            text = path.read_text(encoding="utf-8")
            self.assertIn("L-WATER-001", text)
            self.assertIn("北小湖", text)
            self.assertEqual(len(changes), 1)

    def test_display_save_creates_paper_section(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "display.yaml"
            docs = Docs(place=None, raw=raw_docs(), files={"display": path})  # type: ignore[arg-type]
            changes = save_patches(docs, [
                {"path": "/display/display/a3/grid", "value": True},
            ])
            text = path.read_text(encoding="utf-8")
            self.assertIn("a3", text)
            self.assertIn("grid: true", text)
            self.assertEqual(len(changes), 1)

    def test_save_preserves_comments(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "layout.yaml"
            path.write_text(
                "# 顶部注释\nversion: 1\n"
                "papers:\n"
                "  a3:\n"
                "    card:\n"
                "      # X 注释\n"
                "      x_mm: 10\n"
                "      y_mm: 3\n",
                encoding="utf-8",
            )
            raw = raw_docs()
            raw["layout"] = {
                "version": 1,
                "papers": {"a3": {"card": {"anchor": "top-left", "x_mm": 10, "y_mm": 3, "width_mm": 116.3}}},
            }
            docs = Docs(place=None, raw=raw, files={"layout": path})  # type: ignore[arg-type]
            changes = save_patches(docs, [
                {"path": "/layout/papers/a3/card/x_mm", "value": 12.5},
            ])
            text = path.read_text(encoding="utf-8")
            self.assertIn("# 顶部注释", text)
            self.assertIn("# X 注释", text)
            self.assertIn("x_mm: 12.5", text)
            self.assertIn("y_mm: 3", text)
            self.assertEqual(len(changes), 1)
            self.assertIn("x_mm: 12.5", changes[0]["diff"])


if __name__ == "__main__":
    unittest.main()


class DraftExportTests(unittest.TestCase):
    def test_stamp_draft_watermark(self):
        import pymupdf
        from wayfolio.postprocess import stamp_draft

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "draft.pdf"
            doc = pymupdf.open()
            page = doc.new_page()
            page.insert_text((72, 72), "hello")
            doc.save(path)
            doc.close()
            stamp_draft(path)
            text = pymupdf.open(path)[0].get_text()
            self.assertIn("DRAFT", text)
            self.assertIn("hello", text)


class DarkThemeBoxTests(unittest.TestCase):
    def test_dark_card_and_legend_are_detected(self):
        import pymupdf
        from wayfolio.editor.boxes import MM, extract_boxes

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "dark.pdf"
            doc = pymupdf.open()
            page = doc.new_page(width=420 * MM, height=297 * MM)
            dark = (0.04, 0.086, 0.157)
            page.draw_rect(
                pymupdf.Rect(45.3 * MM, 19.0 * MM, 147.4 * MM, 53.19 * MM),
                fill=dark,
                color=None,
            )
            page.draw_rect(
                pymupdf.Rect(30.0 * MM, 232.6 * MM, 83.19 * MM, 282.0 * MM),
                fill=dark,
                color=None,
            )
            doc.save(path)
            doc.close()
            boxes = extract_boxes(path, 15.0)["boxes"]
            self.assertIn("card", boxes)
            self.assertIn("legend", boxes)
            self.assertAlmostEqual(boxes["card"]["x"], 45.3, places=1)
            self.assertAlmostEqual(boxes["legend"]["x"], 30.0, places=1)


class LineSpacingSchemaTests(unittest.TestCase):
    def test_line_spacing_roundtrip_and_bounds(self):
        from wayfolio.editor.schema import validate_docs

        docs = raw_docs()
        paper = docs["layout"]["papers"]["a3"]
        paper["card"]["line_spacing"] = 1.25
        paper["legend"] = {"line_spacing": 1.4}
        validate_docs(docs)

        paper["card"]["line_spacing"] = 3.0
        with self.assertRaises(ValidationError):
            validate_docs(docs)


class MovedBoxTests(unittest.TestCase):
    def test_card_detected_after_moving_right(self):
        import pymupdf
        from wayfolio.editor.boxes import MM, extract_boxes

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "moved.pdf"
            doc = pymupdf.open()
            page = doc.new_page(width=420 * MM, height=297 * MM)
            card = pymupdf.Rect(180 * MM, 20 * MM, 282 * MM, 55 * MM)
            legend = pymupdf.Rect(30 * MM, 220 * MM, 83 * MM, 270 * MM)
            page.draw_rect(card, fill=(0.96, 0.96, 0.96), color=None)
            page.draw_rect(legend, fill=(0.96, 0.96, 0.96), color=None)
            page.insert_text((185 * MM, 30 * MM), "Moved Card")
            page.insert_text((35 * MM, 230 * MM), "图例")
            doc.save(path)
            doc.close()
            boxes = extract_boxes(
                path,
                15.0,
                texts={"card": ["Moved Card"], "legend": ["图例"]},
            )["boxes"]
            self.assertIn("card", boxes)
            self.assertIn("legend", boxes)
            self.assertGreater(boxes["card"]["x"], 90)


class LegendGapSchemaTests(unittest.TestCase):
    def test_legend_gap_bounds(self):
        from wayfolio.editor.schema import validate_docs

        docs = raw_docs()
        paper = docs["layout"]["papers"]["a3"]
        paper["legend"] = {"title_gap_mm": 8.0, "group_gap_mm": 4.0}
        validate_docs(docs)
        paper["legend"]["title_gap_mm"] = -1
        with self.assertRaises(ValidationError):
            validate_docs(docs)


class LegendVisibilityPatchTests(unittest.TestCase):
    def test_title_show_patches(self):
        out = apply_patches(raw_docs(), [
            {"path": "/legend/title_show", "value": False},
            {"path": "/legend/categories/title_show", "value": True},
            {"path": "/legend/transit/title_show", "value": False},
        ])
        self.assertFalse(out["legend"]["title_show"])
        self.assertTrue(out["legend"]["categories"]["title_show"])
        self.assertFalse(out["legend"]["transit"]["title_show"])
