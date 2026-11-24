"""地点注册表单测。"""

import unittest

from wayfolio.place import available_places, resolve_place


class TestPlace(unittest.TestCase):
    def test_available(self):
        ids = {p.id for p in available_places()}
        self.assertIn("beijing/haidian/zizhuyuan", ids)

    def test_resolve(self):
        place = resolve_place("beijing/haidian/zizhuyuan")
        self.assertTrue(place.park.exists())
        self.assertTrue(place.trip.exists())
        self.assertTrue(place.boundary.exists())
        self.assertTrue(place.pois.exists())

    def test_unknown(self):
        with self.assertRaises(ValueError):
            resolve_place("no/such/place")


if __name__ == "__main__":
    unittest.main()
