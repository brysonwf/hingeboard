# SPDX-License-Identifier: GPL-2.0-or-later
"""Where the small pictures of all windows go."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    from hbdock.overview import NAME, arrange
except (ImportError, ValueError) as e:
    raise unittest.SkipTest(str(e)) from e


class Arrange(unittest.TestCase):
    def test_all_fit_and_none_overlap(self):
        for count in range(1, 24):
            sizes = [(3840, 2000), (900, 600), (400, 1400)] * 8
            places = arrange(sizes[:count], 3720, 2040)
            self.assertEqual(len(places), count)
            for i, (x, y, w, h) in enumerate(places):
                self.assertTrue(x >= -.01 and y >= -.01 and x + w <= 3720.01 and y + h + NAME <= 2040.01, (count, i))
                self.assertAlmostEqual(w / h, sizes[i][0] / sizes[i][1], 3)
                for a, b, c, d in places[:i]:
                    self.assertTrue(x >= a + c or a >= x + w or y >= b + d + NAME or b >= y + h + NAME, (count, i))

    def test_one_small_window_is_not_blown_up(self):
        self.assertEqual(arrange([(400, 300)], 3720, 2040)[0][2:], (400, 300))
        self.assertEqual(arrange([], 100, 100), [])


if __name__ == "__main__":
    unittest.main()
