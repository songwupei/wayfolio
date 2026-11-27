import unittest
from pathlib import Path

from pydantic import ValidationError

from wayfolio.config import Layer, LayersConfig, PaperConfig, StyleConfig, load_bundle

ROOT = Path(__file__).resolve().parents[1]


class TestPaper(unittest.TestCase):
    def test_a4_content(self):
        p = PaperConfig(
            id="a4", mode="booklet", width="210mm", height="297mm",
            margins={"inside": "22mm", "outside": "14mm", "top": "16mm", "bottom": "20mm"},
        )
        self.assertEqual(p.content_mm, (174.0, 261.0))

    def test_a0_uniform_margins(self):
        p = PaperConfig(
            id="a0", mode="poster", width="1189mm", height="841mm", margins="25mm",
        )
        self.assertEqual(p.content_mm, (1139.0, 791.0))

    def test_bad_length(self):
        with self.assertRaises(ValidationError):
            PaperConfig(id="x", mode="poster", width="210", height="297mm", margins="25mm")


class TestStyle(unittest.TestCase):
    def test_bad_color(self):
        with self.assertRaises(ValidationError):
            StyleConfig(id="x", palette={"paper": "F7F3EA"}, fonts={})

    def test_bad_opacity(self):
        with self.assertRaises(ValidationError):
            StyleConfig(
                id="x", palette={"paper": "#F7F3EA"}, fonts={}, opacity={"building": 2}
            )


class TestLayers(unittest.TestCase):
    def test_missing_order_layer(self):
        with self.assertRaises(ValidationError):
            LayersConfig(
                id="x", order=["a", "b"], layers={"a": Layer(type="fill")}
            )

    def test_duplicate_order(self):
        with self.assertRaises(ValidationError):
            LayersConfig(
                id="x", order=["a", "a"], layers={"a": Layer(type="fill")}
            )


class TestBundle(unittest.TestCase):
    def test_sample_bundle(self):
        bundle = load_bundle(
            ROOT / "config/paper_a4.yaml",
            ROOT / "config/style_paper_b.yaml",
            ROOT / "config/layers_booklet.yaml",
            ROOT / "config/vector.yaml",
        )
        self.assertEqual(bundle["paper"]["content"], [174.0, 261.0])
        self.assertEqual(len(bundle["layers"]["order"]), 14)
        self.assertNotIn("fade", bundle["layers"]["order"])
        self.assertIn("vector", bundle)
        self.assertEqual(bundle["vector"]["source"]["mode"], "auto")


if __name__ == "__main__":
    unittest.main()
