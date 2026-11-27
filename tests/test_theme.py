"""vector 主题加载与注入的单测。"""

import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from wayfolio.theme import available_themes, load_theme, load_theme_name


class TestTheme(unittest.TestCase):
    def test_available(self):
        ids = {t.id for t in available_themes()}
        self.assertIn("mediterranean_summer_plus", ids)
        self.assertIn("midnight_blue", ids)
        self.assertIn("paper_ink", ids)

    def test_load_and_apply(self):
        theme = load_theme("midnight-blue")
        self.assertEqual(theme.palette["paper"], "#0A1628")
        bundle = {"style": {"palette": {}}}
        theme.apply_typst(bundle)
        self.assertEqual(bundle["style"]["palette"]["paper"], "#0A1628")
        self.assertEqual(bundle["style"]["palette"]["road_trunk"], theme.palette["road_major"])

    def test_load_selected_name(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "theme_override.yaml"
            path.write_text("version: 1\ntheme: midnight_blue\npalette: {}\n", encoding="utf-8")
            self.assertEqual(load_theme_name(path), "midnight_blue")
        self.assertIsNone(load_theme_name(None))

    def test_unknown(self):
        with self.assertRaises(ValueError):
            load_theme("no_such_theme")


if __name__ == "__main__":
    unittest.main()
