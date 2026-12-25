"""Casos obligatorios del reglamento (A-M) y reglas relacionadas."""

import unittest
from itertools import product

from models.hunt import HuntReport, HuntTypes
from models.user import MonsterHunterGames, Ranks, SubRanks
from services.ranking import (
    POINTS_PER_SUBRANK,
    apply_points,
    calculate_score,
    get_bonus,
    get_multiplier,
    points_per_minute,
)

NORMAL, CURTIDO, ARCHICURTIDO = HuntTypes
BAJO, ALTO, MAESTRO = SubRanks
START = (Ranks.PAPEL_CON_DIARREA, BAJO, 0)


def make_report(hunt_type=NORMAL, **changes) -> HuntReport:
    """Misión de rango alto en grupo, ganada y sin desmayos, salvo que se indique otra cosa."""
    values = {
        "game": MonsterHunterGames.MH_WORLD,
        "hunt_type": hunt_type,
        "quest_rank": ALTO,
        "won": True,
        "deaths": 0,
        "solo": False,
        "monsters": 1,
    }
    return HuntReport(**(values | changes))


def total(hunt_type=NORMAL, **changes) -> int:
    return calculate_score(make_report(hunt_type, **changes)).total


class RulebookScoreTests(unittest.TestCase):
    def test_a_normal(self):
        self.assertEqual(total(), 40)

    def test_b_normal_solo(self):
        # 40 + 40 × 1
        self.assertEqual(total(solo=True), 80)

    def test_c_curtido_solo(self):
        self.assertEqual(total(CURTIDO, solo=True), 160)

    def test_d_archicurtido_solo(self):
        self.assertEqual(total(ARCHICURTIDO, solo=True), 500)

    def test_e_maximum(self):
        """El reglamento pedía 1500 con las 9 estrellas, que ya no existen.

        Son (250 + 250 × (0,5 + 1 + 0,3)) × 4 monstruos = 700 × 4 = 2800.
        """
        values = {"quest_rank": MAESTRO, "solo": True, "monsters": 4}
        self.assertEqual(total(ARCHICURTIDO, **values), 2800)

    def test_formula_example(self):
        """80 + 80 × (1 + 0,3) = 184 por monstruo: con 2 monstruos, 368."""
        self.assertEqual(total(CURTIDO, solo=True, monsters=2), 368)

    def test_f_win_with_two_deaths(self):
        self.assertEqual(total(deaths=2), -80)

    # G, H, I y J usan las penalizaciones que sustituyen a las del reglamento original:
    # -60 por desmayo, -100 por derrota y -180 como máximo, sin penalización especial.
    def test_g_defeat(self):
        self.assertEqual(total(won=False), -100)

    def test_h_defeat_with_one_death(self):
        self.assertEqual(total(won=False, deaths=1), -160)

    def test_i_group_defeat_with_the_highest_multiplier_uses_the_same_penalty(self):
        """En grupo no se pasa de ×1,8: 1 + 0,5 + 0,3."""
        report = self._defeat_with_every_bonus(solo=False)
        self.assertEqual(get_multiplier(report), 180)
        self.assertEqual(calculate_score(report).total, -160)

    def test_j_solo_defeat_with_the_highest_multiplier_uses_the_same_penalty(self):
        report = self._defeat_with_every_bonus(solo=True)
        self.assertEqual(get_multiplier(report), 280)
        self.assertEqual(calculate_score(report).total, -160)

    def test_m_low_and_master_bonus_are_exclusive(self):
        multipliers = {rank: get_multiplier(make_report(quest_rank=rank)) for rank in SubRanks}
        self.assertEqual(multipliers, {BAJO: 50, ALTO: 100, MAESTRO: 150})

    @staticmethod
    def _defeat_with_every_bonus(solo: bool) -> HuntReport:
        return make_report(
            CURTIDO, quest_rank=MAESTRO, monsters=2, solo=solo, won=False, deaths=1
        )


class ScoreRuleTests(unittest.TestCase):
    def test_master_rank_is_one_and_a_half(self):
        for hunt_type, points in ((NORMAL, 60), (CURTIDO, 120), (ARCHICURTIDO, 375)):
            with self.subTest(hunt_type=hunt_type):
                self.assertEqual(total(hunt_type, quest_rank=MAESTRO), points)
        # Se suma a las demás bonificaciones: 40 + 40 × (0,5 + 1)
        self.assertEqual(total(quest_rank=MAESTRO, solo=True), 100)

    def test_archicurtido_by_rank(self):
        self.assertEqual(total(ARCHICURTIDO), 250)
        self.assertEqual(total(ARCHICURTIDO, quest_rank=MAESTRO), 375)
        self.assertEqual(total(ARCHICURTIDO, quest_rank=MAESTRO, solo=True), 625)

    def test_low_rank_gives_half_of_high_rank(self):
        self.assertEqual(total(quest_rank=BAJO), 20)
        self.assertEqual(total(CURTIDO, quest_rank=BAJO), 40)
        self.assertEqual(total(quest_rank=BAJO, solo=True), 40)
        for hunt_type, solo, monsters in product((NORMAL, CURTIDO), (False, True), (1, 2)):
            values = {"solo": solo, "monsters": monsters}
            with self.subTest(hunt_type=hunt_type, **values):
                low = total(hunt_type, quest_rank=BAJO, **values)
                self.assertEqual(low * 2, total(hunt_type, **values))

    def test_bonuses_add_up_from_the_base_value(self):
        """No se encadenan: ×0,5 + ×1 = ×1,5, sobre la base. En centésimas."""
        self.assertEqual(get_bonus(make_report()), 0)
        self.assertEqual(get_bonus(make_report(quest_rank=MAESTRO, solo=True)), 150)
        self.assertEqual(get_bonus(make_report(solo=True, monsters=2)), 130)
        # El rango bajo no es una bonificación: divide el total
        self.assertEqual(get_bonus(make_report(quest_rank=BAJO, solo=True)), 100)
        self.assertEqual(get_multiplier(make_report(quest_rank=BAJO, solo=True)), 100)

    def test_points_are_multiplied_by_the_number_of_monsters(self):
        """Con 2 a 4 monstruos la bonificación es la misma, 0,3, y el resultado se
        multiplica por cuántos eran: (40 + 40 × 0,3) × n."""
        self.assertEqual([total(monsters=n) for n in range(1, 5)], [40, 104, 156, 208])
        self.assertEqual(total(CURTIDO, monsters=3), 312)
        # En rango bajo también: (40 + 40 × 0,3) × 0,5 × 3
        self.assertEqual(total(quest_rank=BAJO, monsters=3), 78)

    def test_penalties_are_not_multiplied_by_the_monsters(self):
        self.assertEqual(total(won=False, deaths=1, monsters=4), -160)
        # 208 ganados y 60 de un desmayo
        self.assertEqual(total(deaths=1, monsters=4), 148)
        self.assertFalse(make_report(monsters=1).multiple_targets)
        self.assertTrue(make_report(monsters=4).multiple_targets)

    def test_penalty_is_capped(self):
        self.assertEqual([total(won=False, deaths=n) for n in range(4)], [-100, -160, -180, -180])
        self.assertEqual([total(deaths=n) for n in range(5)], [40, -20, -80, -140, -140])

    def test_every_combination_is_exact_and_within_limits(self):
        flags = (False, True)
        for hunt_type, rank, solo, monsters, won, deaths in product(
            HuntTypes, SubRanks, flags, range(1, 5), flags, range(6)
        ):
            if hunt_type is ARCHICURTIDO and rank is BAJO:
                continue  # no existen
            report = make_report(
                hunt_type,
                quest_rank=rank,
                solo=solo,
                monsters=monsters,
                won=won,
                deaths=deaths,
            )
            score = calculate_score(report)
            with self.subTest(report=report):
                self.assertEqual(score.base * score.multiplier % 100, 0)
                self.assertLessEqual(score.lost, 180)
                self.assertEqual(score.earned > 0, won)

    def test_points_per_minute(self):
        self.assertEqual(points_per_minute(40, 5 * 60), 8)
        self.assertEqual(points_per_minute(80, 10 * 60), 8)
        self.assertEqual(points_per_minute(250, 25 * 60), 10)


class ProgressionTests(unittest.TestCase):
    def test_k_surplus_is_lost(self):
        """El reglamento conservaba los sobrantes; después se decidió borrarlos al subir."""
        self.assertEqual(
            apply_points(Ranks.PAPEL_CON_DIARREA, BAJO, 190, 40),
            (Ranks.PAPEL_CON_DIARREA, ALTO, 0),
        )

    def test_l_cannot_skip_a_subrank_or_rank(self):
        self.assertEqual(apply_points(*START, 1200), (Ranks.PAPEL_CON_DIARREA, ALTO, 0))
        self.assertEqual(
            apply_points(Ranks.PAPEL_CON_DIARREA, MAESTRO, 0, 1200), (Ranks.BOLA_DE_LEFA, BAJO, 0)
        )

    def test_subrank_changes_at_its_exact_cost(self):
        self.assertEqual(apply_points(*START, 199), (Ranks.PAPEL_CON_DIARREA, BAJO, 199))
        self.assertEqual(apply_points(*START, 200), (Ranks.PAPEL_CON_DIARREA, ALTO, 0))

    def test_whole_progression_costs_15600(self):
        """Pasa por los 24 subrangos en orden, con puntos exactos para no perder ninguno."""
        self.assertEqual(sum(POINTS_PER_SUBRANK.values()) * len(SubRanks), 15600)
        state, visited = START, [START[:2]]
        for _ in range(15600 // 20):
            state = apply_points(*state, 20)
            if state[:2] != visited[-1]:
                visited.append(state[:2])
        self.assertEqual(visited, list(product(Ranks, SubRanks)))
        self.assertEqual(state, (Ranks.EL_SI_DE_FATALIS, MAESTRO, 1300))

    def test_last_subrank_keeps_adding_points(self):
        last = (Ranks.EL_SI_DE_FATALIS, MAESTRO)
        self.assertEqual(apply_points(*last, 1290, 500), (*last, 1790))

    def test_losing_points_can_lower_subrank_but_not_below_zero(self):
        self.assertEqual(
            apply_points(Ranks.BOLA_DE_LEFA, BAJO, 10, -20),
            (Ranks.PAPEL_CON_DIARREA, MAESTRO, 190),
        )
        self.assertEqual(apply_points(*START, -180), START)


if __name__ == "__main__":
    unittest.main()
