import unittest

from wayfolio.crs import BBox, bbox_aspect, bbox_to_mercator, transform_bbox, wgs84_to_gcj02
from wayfolio.grid import (
    A0,
    A3,
    A4,
    cell_order,
    cell_states,
    expand_to_aspect,
    get_paper,
    locate_cell,
    page_aspect_matches,
    page_bbox,
    poster_bbox,
    split_cells,
)

PARK = BBox(116.3050, 39.9360, 116.3220, 39.9450)
COLS = ["A", "B", "C"]
ROWS = [1, 2, 3]


def merc_area(b: BBox) -> float:
    x0, y0, x1, y1 = bbox_to_mercator(b)
    return (x1 - x0) * (y1 - y0)


class TestPaper(unittest.TestCase):
    def test_a4_content(self):
        self.assertAlmostEqual(A4.content_w_mm, 174.0)
        self.assertAlmostEqual(A4.content_h_mm, 261.0)
        self.assertAlmostEqual(A4.aspect, 2 / 3, places=12)

    def test_a0_content(self):
        self.assertAlmostEqual(A0.content_w_mm, 1139.0)
        self.assertAlmostEqual(A0.content_h_mm, 791.0)
        self.assertTrue(A0.landscape)

    def test_a3_content(self):
        self.assertAlmostEqual(A3.content_w_mm, 390.0)
        self.assertAlmostEqual(A3.content_h_mm, 267.0)
        self.assertEqual(A3.mode, "poster")

    def test_get_paper(self):
        self.assertIs(get_paper("A4"), A4)
        self.assertIs(get_paper("a0"), A0)
        self.assertIs(get_paper("a3"), A3)
        with self.assertRaises(ValueError):
            get_paper("a2")


class TestSplitCells(unittest.TestCase):
    def setUp(self):
        self.cells = split_cells(PARK, COLS, ROWS)

    def test_count_and_labels(self):
        self.assertEqual(len(self.cells), 9)
        self.assertEqual(set(self.cells), {f"{c}{r}" for c in COLS for r in ROWS})

    def test_row_one_is_north(self):
        self.assertGreater(self.cells["A1"].north, self.cells["A3"].north)
        self.assertGreater(self.cells["A1"].south, self.cells["A3"].south)

    def test_column_a_is_west(self):
        self.assertLess(self.cells["A1"].west, self.cells["C1"].west)

    def test_visual_heights_are_equal(self):
        def h(label):
            _, y0, _, y1 = bbox_to_mercator(self.cells[label])
            return y1 - y0

        self.assertAlmostEqual(h("A1"), h("A2"), places=6)
        self.assertAlmostEqual(h("A2"), h("A3"), places=6)

    def test_cells_partition_the_park(self):
        self.assertAlmostEqual(
            sum(merc_area(c) for c in self.cells.values()) / merc_area(PARK),
            1.0,
            places=9,
        )

    def test_cells_do_not_overlap(self):
        labels = list(self.cells)
        for i, a in enumerate(labels):
            for b in labels[i + 1 :]:
                self.assertFalse(self.cells[a].intersects(self.cells[b]))

    def test_year_label_order(self):
        shuffled = ["C3", "A2", "B1", "A1", "C1", "B3", "A3", "C2", "B2"]
        self.assertEqual(
            cell_order(shuffled, COLS, ROWS),
            ["A1", "B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3"],
        )


class TestCellStates(unittest.TestCase):
    def setUp(self):
        self.cells = split_cells(PARK, COLS, ROWS)

    def test_full_partial_out(self):
        cell = self.cells["B2"]
        mid_lon = (cell.west + cell.east) / 2

        day = cell
        self.assertEqual(cell_states(self.cells, day)["B2"], "full")

        day = BBox(cell.west, cell.south, mid_lon, cell.north)
        states = cell_states(self.cells, day)
        self.assertEqual(states["B2"], "partial")
        self.assertEqual(states["A2"], "out")

    def test_touching_neighbour_is_out(self):
        states = cell_states(self.cells, self.cells["A1"])
        self.assertEqual(states["B1"], "out")
        self.assertEqual(states["A2"], "out")


class TestPageBBox(unittest.TestCase):
    def test_expand_to_aspect_ratio(self):
        cell = split_cells(PARK, COLS, ROWS)["B2"]
        out = expand_to_aspect(cell, 2 / 3, pad=1.08)
        self.assertAlmostEqual(bbox_aspect(out), 2 / 3, places=9)

    def test_expand_keeps_projected_center(self):
        # 视觉居中应在 Mercator 米制下成立；纬度中心会因投影非线性略有偏移
        cell = split_cells(PARK, COLS, ROWS)["B1"]
        out = expand_to_aspect(cell, 0.7, pad=1.0)
        x0, y0, x1, y1 = bbox_to_mercator(cell)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        ox, oy, ex, ey = bbox_to_mercator(out)
        self.assertAlmostEqual((ox + ex) / 2, cx, places=6)
        self.assertAlmostEqual((oy + ey) / 2, cy, places=6)

    def test_a4_page_bbox(self):
        cell = split_cells(PARK, COLS, ROWS)["B2"]
        page = page_bbox(cell, A4)
        self.assertTrue(page_aspect_matches(page, A4))

    def test_a0_poster_bbox(self):
        page = poster_bbox(PARK, A0)
        self.assertTrue(page_aspect_matches(page, A0))

    def test_page_bbox_covers_cell(self):
        cell = split_cells(PARK, COLS, ROWS)["C3"]
        page = page_bbox(cell, A4, pad=1.08)
        self.assertTrue(page.contains_bbox(cell))


class TestCrsConsistency(unittest.TestCase):
    def test_same_cell_in_both_crs(self):
        wgs_cells = split_cells(PARK, COLS, ROWS)
        gcj_park = transform_bbox(PARK, wgs84_to_gcj02)
        gcj_cells = split_cells(gcj_park, COLS, ROWS)

        lon, lat = PARK.center
        glon, glat = wgs84_to_gcj02(lon, lat)

        self.assertEqual(locate_cell(wgs_cells, lon, lat), "B2")
        self.assertEqual(locate_cell(gcj_cells, glon, glat), "B2")


if __name__ == "__main__":
    unittest.main()
