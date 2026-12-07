"""AMap 风格徽章素材的单测。"""

import unittest
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "amap-icons"


class TestAmapIcons(unittest.TestCase):
    def test_manifest(self):
        data = yaml.safe_load((ASSETS / "manifest.yaml").read_text(encoding="utf-8"))
        self.assertEqual(
            set(data["badges"]),
            {
                "sight", "food", "parking", "bus", "toilet", "shop", "metro",
                "entrance", "service", "bridge", "dock", "playground",
            },
        )
        for item in data["badges"].values():
            path = ASSETS / item["file"]
            self.assertTrue(path.exists(), path)
            with Image.open(path) as im:
                self.assertEqual(im.size, (128, 128))

    def test_license_note(self):
        text = (ASSETS / "README.md").read_text(encoding="utf-8")
        self.assertIn("CC BY 4.0", text)
        self.assertIn("fontawesome.com", text)


if __name__ == "__main__":
    unittest.main()
