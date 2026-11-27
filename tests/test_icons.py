"""主题化 POI 图标：preset、目录与图例路径。"""

from __future__ import annotations

import unittest
from pathlib import Path

from wayfolio.icons import icon_dir, legend_icon_path, resolve_style, rewrite_legend_icons
from wayfolio.theme import load_theme


class ThemeIconTests(unittest.TestCase):
    def test_midnight_preset(self):
        theme = load_theme("midnight_blue")
        self.assertEqual(theme.icons["glyph"], "mono")
        self.assertEqual(theme.icons["fill"], "building")
        self.assertEqual(theme.icons["category_overrides"]["food"], "accent")
        self.assertEqual(resolve_style(theme), "badge")
        self.assertEqual(resolve_style(theme, "ring"), "ring")

    def test_icon_dirs_exist_for_all_themes_and_styles(self):
        for name in ("mediterranean_summer_plus", "midnight_blue", "paper_ink"):
            theme = load_theme(name)
            for style in ("badge", "ring"):
                directory = icon_dir(theme, style)
                self.assertIsNotNone(directory, f"{name}/{style}")
                self.assertTrue((directory / "sight.png").exists(), directory)

    def test_legend_paths_follow_theme(self):
        theme = load_theme("midnight_blue")
        path = legend_icon_path("assets/amap-icons/badges/sight.png", theme, "ring")
        self.assertIn("themes/midnight_blue/ring/badges/sight.png", path)
        self.assertTrue((Path.cwd() / path).exists())

        doc = {"categories": {"items": [
            {"icon": "assets/amap-icons/badges/sight.png"},
            {"icon": "assets/amap-icons/lines/m9.png"},
        ]}}
        out = rewrite_legend_icons(doc, theme, "badge")
        self.assertIn("themes/midnight_blue/badge/badges/sight.png", out["categories"]["items"][0]["icon"])
        self.assertEqual(out["categories"]["items"][1]["icon"], "assets/amap-icons/lines/m9.png")

    def test_theme_profile_icon_style_roundtrip(self):
        from wayfolio.theme_profiles import theme_profiles_from_doc

        profiles = theme_profiles_from_doc({
            "version": 3,
            "active": "midnight_blue",
            "profiles": {
                "midnight_blue": {"palette": {}, "display": {}, "legend_hidden": [], "icon_style": "ring"},
            },
        })
        self.assertEqual(profiles.active, "midnight_blue")
        self.assertEqual(profiles.profile().icon_style, "ring")
        self.assertEqual(profiles.as_dict()["profiles"]["midnight_blue"]["icon_style"], "ring")


if __name__ == "__main__":
    unittest.main()


class IconConfigRewriteTests(unittest.TestCase):
    def test_station_badges_exist(self):
        theme = load_theme("midnight_blue")
        for style in ("badge", "ring"):
            directory = icon_dir(theme, style)
            self.assertTrue((directory / "station-4-9-16.png").exists())
            self.assertTrue((directory / "line-label-pill.png").exists())

    def test_rewrite_legend_for_config(self):
        from wayfolio.icons import rewrite_legend_for_config

        doc = {"categories": {"items": [
            {"icon": "assets/amap-icons/badges/sight.png"},
        ]}}
        out = rewrite_legend_for_config(doc, {"icon_theme": {"id": "midnight_blue", "style": "ring"}})
        self.assertIn("themes/midnight_blue/ring/badges/sight.png", out["categories"]["items"][0]["icon"])
        self.assertIn("amap-icons/badges/sight.png", rewrite_legend_for_config(doc, {})["categories"]["items"][0]["icon"])
