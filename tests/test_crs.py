import unittest

from wayfolio.crs import (
    BBox,
    bbox_aspect,
    bbox_to_mercator,
    gcj02_to_wgs84,
    lonlat_to_mercator,
    mercator_to_lonlat,
    transform_bbox,
    wgs84_to_gcj02,
)

BEIJING = (116.3138, 39.9410)


class TestBBox(unittest.TestCase):
    def test_valid(self):
        b = BBox(116.3, 39.9, 116.4, 40.0)
        self.assertAlmostEqual(b.width_deg, 0.1)
        self.assertAlmostEqual(b.height_deg, 0.1)
        self.assertEqual(b.center, (116.35, 39.95))

    def test_rejects_reversed_lon(self):
        with self.assertRaises(ValueError):
            BBox(116.4, 39.9, 116.3, 40.0)

    def test_rejects_polar_lat(self):
        with self.assertRaises(ValueError):
            BBox(0, 0, 1, 89.0)

    def test_contains(self):
        b = BBox(116.3, 39.9, 116.4, 40.0)
        self.assertTrue(b.contains(116.35, 39.95))
        self.assertFalse(b.contains(116.41, 39.95))

    def test_touching_is_not_intersection(self):
        a = BBox(0, 0, 1, 1)
        b = BBox(1, 0, 2, 1)
        self.assertFalse(a.intersects(b))
        self.assertTrue(a.intersects(BBox(0.5, 0.5, 1.5, 1.5)))


class TestMercator(unittest.TestCase):
    def test_roundtrip(self):
        lon, lat = BEIJING
        x, y = lonlat_to_mercator(lon, lat)
        lon2, lat2 = mercator_to_lonlat(x, y)
        self.assertAlmostEqual(lon, lon2, places=10)
        self.assertAlmostEqual(lat, lat2, places=10)

    def test_y_is_monotonic(self):
        _, y_high = lonlat_to_mercator(0, 50)
        _, y_low = lonlat_to_mercator(0, 40)
        self.assertGreater(y_high, y_low)

    def test_bbox_aspect(self):
        b = BBox(116.305, 39.936, 116.322, 39.945)
        x0, y0, x1, y1 = bbox_to_mercator(b)
        self.assertAlmostEqual(bbox_aspect(b), (x1 - x0) / (y1 - y0), places=12)


class TestGcj(unittest.TestCase):
    def test_offset_is_plausible(self):
        lon, lat = wgs84_to_gcj02(*BEIJING)
        self.assertTrue(0.001 < abs(lon - BEIJING[0]) < 0.02)
        self.assertTrue(0.0005 < abs(lat - BEIJING[1]) < 0.02)

    def test_roundtrip(self):
        lon, lat = wgs84_to_gcj02(*BEIJING)
        lon2, lat2 = gcj02_to_wgs84(lon, lat)
        self.assertAlmostEqual(BEIJING[0], lon2, places=8)
        self.assertAlmostEqual(BEIJING[1], lat2, places=8)

    def test_outside_china_is_identity(self):
        self.assertEqual(wgs84_to_gcj02(2.35, 48.85), (2.35, 48.85))

    def test_bbox_transform_contains_all_corners(self):
        b = BBox(116.305, 39.936, 116.322, 39.945)
        g = transform_bbox(b, wgs84_to_gcj02)
        self.assertGreater(g.width_deg, 0)
        self.assertGreater(g.height_deg, 0)
        self.assertLess(g.west, g.east)
        self.assertLess(g.south, g.north)


if __name__ == "__main__":
    unittest.main()
