"""显式 --theme 与 theme_override.active 的优先级。"""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from wayfolio.build import resolve_theme_selection
from wayfolio.theme import load_theme
from wayfolio.theme_profiles import load_theme_profiles

OVERRIDE = """version: 3
active: paper_ink
profiles:
  paper_ink:
    palette: {paper: '#111111'}
  midnight_blue:
    palette: {paper: '#0A1628'}
"""


class ThemePrecedenceTests(unittest.TestCase):
    def _profiles(self, tmp: str):
        path = Path(tmp) / "theme_override.yaml"
        path.write_text(OVERRIDE, encoding="utf-8")
        return load_theme_profiles(path)

    def test_explicit_theme_beats_active(self):
        with TemporaryDirectory() as tmp:
            profiles = self._profiles(tmp)
        theme, profile = resolve_theme_selection(
            load_theme("midnight_blue"), profiles, "vector"
        )
        self.assertEqual(theme.id, "midnight_blue")
        self.assertEqual(profile.palette["paper"], "#0A1628")

    def test_active_used_without_explicit_theme(self):
        with TemporaryDirectory() as tmp:
            profiles = self._profiles(tmp)
        theme, profile = resolve_theme_selection(None, profiles, "vector")
        self.assertEqual(theme.id, "paper_ink")
        self.assertEqual(profile.palette["paper"], "#111111")


if __name__ == "__main__":
    unittest.main()
