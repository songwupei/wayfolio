"""英文作品集文案本地化的单测。"""

from __future__ import annotations

import unittest

from wayfolio.localize import line_label_en, localize_card, localize_legend


class LineLabelTest(unittest.TestCase):
    def test_chinese_line_number(self) -> None:
        self.assertEqual(line_label_en({"label": "16号线"}), "Line 16")

    def test_line_id(self) -> None:
        self.assertEqual(line_label_en({"line": "M4"}), "Line 4")

    def test_explicit_english(self) -> None:
        self.assertEqual(line_label_en({"label": "16号线", "label_en": "Line 16 Express"}), "Line 16 Express")

    def test_unknown(self) -> None:
        self.assertIsNone(line_label_en({"label": "机场线"}))


class LocalizeLegendTest(unittest.TestCase):
    def test_categories_and_transit(self) -> None:
        legend = {
            "title": "图例",
            "categories": {
                "title": "POI 分类 / Categories",
                "items": [
                    {"category": "entrance", "label": "出入口"},
                    {"category": "toilet", "label": "公共厕所", "label_en": "WC"},
                    {"label": "地铁站", "layer": "transit.stations"},
                ],
            },
            "transit": {
                "title": "地铁 / Metro",
                "station_label": "地铁站",
                "items": [{"label": "4号线", "line": "M4"}],
            },
            "levels": {"items": [{"levels": [1], "label": "一级 POI"}, {"levels": [2, 3], "label": "二三级"}]},
            "boundary": {"label": "公园边界"},
        }
        out = localize_legend(legend)
        labels = [item["label"] for item in out["categories"]["items"]]
        self.assertEqual(labels, ["Entrance", "WC", "Metro Station"])
        self.assertEqual(out["categories"]["title"], "Categories")
        self.assertEqual(out["transit"]["title"], "Metro")
        self.assertEqual(out["transit"]["station_label"], "Metro Station")
        self.assertEqual(out["transit"]["items"][0]["label"], "Line 4")
        self.assertEqual([item["label"] for item in out["levels"]["items"]], ["Level 1 POIs", "Level 2–3 POIs"])
        self.assertEqual(out["boundary"]["label"], "Park boundary")
        # 输入不被修改
        self.assertEqual(legend["categories"]["items"][0]["label"], "出入口")

    def test_zh_untouched(self) -> None:
        legend = {"categories": {"items": [{"category": "entrance", "label": "出入口"}]}}
        # 中文构建不会调用 localize_legend；这里验证函数本身只做英文替换
        self.assertEqual(localize_legend(legend)["categories"]["items"][0]["label"], "Entrance")


class LocalizeCardTest(unittest.TestCase):
    def test_prefers_text_en(self) -> None:
        card = {"title": {"text": "紫竹院公园", "text_en": "Zizhuyuan Park"}}
        self.assertEqual(localize_card(card, "Zizhuyuan Park")["title"]["text"], "Zizhuyuan Park")

    def test_falls_back_to_park_name(self) -> None:
        card = {"title": {"text": "紫竹院公园"}}
        self.assertEqual(localize_card(card, "Zizhuyuan Park")["title"]["text"], "Zizhuyuan Park")

    def test_subtitle(self) -> None:
        card = {"subtitle": {"text": "一日", "text_en": "A Day"}}
        self.assertEqual(localize_card(card, "X")["subtitle"]["text"], "A Day")


if __name__ == "__main__":
    unittest.main()
