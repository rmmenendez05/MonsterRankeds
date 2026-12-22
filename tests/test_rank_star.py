"""Estrella de cada subrango: la de rango maestro es el icono de MR."""

import unittest

from models.user import SubRanks
from services.level_icon import render_level_icon
from services.rank_star import render_rank_star

BAJO, ALTO, MAESTRO = SubRanks


class RankStarTests(unittest.TestCase):
    def test_master_rank_uses_the_mr_icon(self):
        for size in (40, 48):
            with self.subTest(size=size):
                star = render_rank_star(MAESTRO, size)
                self.assertEqual(star.tobytes(), render_level_icon("RM", size).tobytes())

    def test_low_and_high_rank_are_still_drawn_stars(self):
        mr = render_level_icon("RM", 48).tobytes()
        for subrank in (BAJO, ALTO):
            with self.subTest(subrank):
                star = render_rank_star(subrank, 48)
                self.assertEqual((star.size, star.mode), ((48, 48), "RGBA"))
                self.assertNotEqual(star.tobytes(), mr)


if __name__ == "__main__":
    unittest.main()
