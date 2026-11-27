from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from wayfolio.theme_profiles import (
    load_theme_profiles,
    theme_profiles_from_doc,
    write_theme_profiles,
)


class ThemeProfileTests(unittest.TestCase):
    def test_legacy_v1(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "theme_override.yaml"
            path.write_text(
                "version: 1\ntheme: midnight_blue\npalette:\n  water: '#123456'\n",
                encoding="utf-8",
            )
            data = load_theme_profiles(path)
            self.assertEqual(data.active, "midnight_blue")
            self.assertEqual(data.profile().palette["water"], "#123456")

    def test_v3_profiles(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "theme_override.yaml"
            path.write_text(
                """version: 3
active: midnight_blue
profiles:
  midnight_blue:
    palette:
      water: '#112233'
    display:
      a3:
        grid: false
    legend_hidden: [category:food]
""",
                encoding="utf-8",
            )
            data = load_theme_profiles(path)
            p = data.profile()
            self.assertFalse(p.display["a3"]["grid"])
            self.assertEqual(p.legend_hidden, ["category:food"])
            self.assertEqual(p.palette["water"], "#112233")

    def test_doc_and_roundtrip(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "theme_override.yaml"
            data = theme_profiles_from_doc(
                {
                    "version": 3,
                    "active": "paper_ink",
                    "profiles": {
                        "paper_ink": {
                            "palette": {"ink": "#000000"},
                            "display": {"a0": {"boundary": True}},
                            "legend_hidden": ["transit:stations"],
                        }
                    },
                }
            )
            write_theme_profiles(path, data)
            again = load_theme_profiles(path)
            self.assertEqual(again.active, "paper_ink")
            self.assertEqual(again.profile().palette["ink"], "#000000")
            self.assertTrue(again.profile().display["a0"]["boundary"])


if __name__ == "__main__":
    unittest.main()
