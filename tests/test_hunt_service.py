"""El registro de cazas de principio a fin, con una base de datos temporal."""

import sqlite3
import tempfile
import unittest
import uuid
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from core import database
from models.hunt import HuntTypes
from models.user import MonsterHunterGames, Ranks, SubRanks
from repository.hunt_repository import HuntRepository
from repository.user_repository import UserRepository
from services.display_names import points_text
from services.hunt_service import (
    CharacterNotFoundError,
    ExcludedQuestError,
    HuntService,
    LowRankArchicurtidoError,
    QuestRankNotAvailableError,
    RiseArchicurtidoError,
)
from services.hunt_stats import calculate_stats
from services.ranking import total_points
from services.user_service import AccountNotFoundError, UserService

from tests.test_ranking import make_report

WORLD, RISE, WILDS = MonsterHunterGames
PLAYER = 77
USER = str(uuid.uuid4())


class DatabaseTestCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "test.db"
        patcher = patch.object(database, "DATABASE_FILE", self.file)
        patcher.start()
        self.addCleanup(patcher.stop)


class HuntServiceTests(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        database.init_database()
        users = UserRepository()
        self.accounts = UserService(users)
        self.service = HuntService(users, HuntRepository())
        self.accounts.login(PLAYER, "ana")
        self.accounts.link(PLAYER, WORLD, "Ana")

    def test_saves_hunt_and_updates_rank(self):
        report = make_report(HuntTypes.CURTIDO, solo=True, monsters=2)
        result = self.service.report_hunt(PLAYER, report)

        # (80 + 80 × (1 + 0,3)) × 2 = 368: sube un subrango y los 168 que sobran se pierden
        self.assertEqual(result.score.total, 368)
        _, (character,) = self.accounts.get_profile(PLAYER)
        self.assertEqual(
            (character.rank, character.subrank, character.rank_exp),
            (Ranks.PAPEL_CON_DIARREA, SubRanks.RANGO_ALTO, 0),
        )
        (hunt,) = self.service.get_history(PLAYER)
        self.assertEqual(hunt.report, result.report)
        self.assertEqual((hunt.report.monsters, hunt.points), (2, 368))

    def test_reaching_the_subrank_cost_goes_up_and_loses_the_surplus(self):
        # 250 + 250 × 1 = 500: sube un subrango y los 300 que sobran se pierden
        self.service.report_hunt(PLAYER, make_report(HuntTypes.ARCHICURTIDO, solo=True))
        _, (character,) = self.accounts.get_profile(PLAYER)
        self.assertEqual(
            (character.rank, character.subrank, character.rank_exp),
            (Ranks.PAPEL_CON_DIARREA, SubRanks.RANGO_ALTO, 0),
        )

    def test_number_of_monsters_is_saved(self):
        for monsters in (1, 4):
            self.service.report_hunt(PLAYER, make_report(monsters=monsters))
            self.assertEqual(self.service.get_history(PLAYER)[0].report.monsters, monsters)

    def test_top_ranks_only_move_with_master_rank_quests(self):
        bajo, alto, maestro = SubRanks
        virgen, rajang, fatalis = list(Ranks)[-3:]
        win, loss = {}, {"won": False, "deaths": 1}
        for start, quest_rank, changes, points, expected in (
            ((rajang, bajo, 500), alto, win, 0, (rajang, bajo, 500)),
            ((rajang, bajo, 500), bajo, loss, 0, (rajang, bajo, 500)),
            ((rajang, bajo, 500), maestro, win, 60, (rajang, bajo, 560)),
            ((rajang, bajo, 0), maestro, loss, -160, (virgen, maestro, 640)),
            ((fatalis, alto, 10), alto, loss, 0, (fatalis, alto, 10)),
            ((fatalis, alto, 1290), maestro, win, 60, (fatalis, maestro, 0)),
            # Para entrar en Fa de Rajang vale cualquier misión
            ((virgen, maestro, 790), alto, win, 40, (rajang, bajo, 0)),
        ):
            with self.subTest(start=start, quest_rank=quest_rank, changes=changes):
                with database.get_connection() as conn:
                    conn.execute("UPDATE characters SET rank = ?, subrank = ?, rank_exp = ?", start)
                self.service.report_hunt(PLAYER, make_report(quest_rank=quest_rank, **changes))
                _, (character,) = self.accounts.get_profile(PLAYER)
                self.assertEqual(
                    (character.rank, character.subrank, character.rank_exp), expected
                )
                self.assertEqual(self.service.get_history(PLAYER)[0].points, points)

    def test_wilds_stops_at_la_prueba_del_virgen(self):
        self.accounts.link(PLAYER, WILDS, "Ana")
        virgen, rajang = list(Ranks)[-3:-1]
        alto, maestro = SubRanks.RANGO_ALTO, SubRanks.RANGO_MAESTRO
        for game, start, won, expected, text in (
            (WILDS, (virgen, alto, 790), True, (virgen, maestro, 0), "0 puntos"),
            (WILDS, (virgen, maestro, 790), True, (virgen, maestro, 830), "830 puntos"),
            (WILDS, (virgen, maestro, 50), False, (virgen, alto, 750), "750 / 800 puntos"),
            (WORLD, (virgen, maestro, 790), True, (rajang, SubRanks.RANGO_BAJO, 0),
             "0 / 1000 puntos"),
        ):
            with self.subTest(game=game, start=start, won=won):
                with database.get_connection() as conn:
                    conn.execute("UPDATE characters SET rank = ?, subrank = ?, rank_exp = ?", start)
                report = make_report(game=game, won=won)
                after = self.service.report_hunt(PLAYER, report).after
                self.assertEqual((after.rank, after.subrank, after.rank_exp), expected)
                self.assertEqual(points_text(after), text)

    def test_history_is_newest_first_and_filters_by_game(self):
        for monsters in (1, 3):
            self.service.report_hunt(PLAYER, make_report(monsters=monsters))
        history = self.service.get_history(PLAYER, WORLD)
        self.assertEqual([h.report.monsters for h in history], [3, 1])
        self.assertEqual(self.service.get_history(PLAYER, WILDS), [])

    def test_stats(self):
        self.assertIsNone(calculate_stats([]))
        self.service.report_hunt(PLAYER, make_report())
        self.service.report_hunt(PLAYER, make_report(won=False, deaths=1))
        stats = calculate_stats(self.service.get_history(PLAYER))
        self.assertEqual((stats.hunts, stats.wins, stats.points, stats.deaths), (2, 1, -120, 1))
        self.assertEqual((stats.best, stats.win_rate), (40, 0.5))

    def test_difficulty_is_the_one_chosen(self):
        """Sin monstruo no hay dificultades fijas: cuenta la que elige el jugador."""
        for hunt_type, points in ((HuntTypes.NORMAL, 40), (HuntTypes.ARCHICURTIDO, 250)):
            with self.subTest(hunt_type=hunt_type):
                result = self.service.report_hunt(PLAYER, make_report(hunt_type))
                self.assertEqual((result.report.hunt_type, result.score.total), (hunt_type, points))

    def test_rise_difficulties(self):
        """En Rise, los curtidos son afligidos o Apex; los archicurtidos, Risen, Amatsu y
        Primordial Malzeno, que solo están en rango maestro."""
        self.accounts.link(PLAYER, RISE, "Ana")
        bajo, alto, maestro = SubRanks
        normal, curtido, archicurtido = HuntTypes
        for hunt_type, rank, points in (
            (normal, alto, 40),
            (curtido, alto, 80),  # los Apex
            (curtido, maestro, 120),
            (archicurtido, maestro, 375),
        ):
            report = make_report(hunt_type, game=RISE, quest_rank=rank)
            with self.subTest(hunt_type=hunt_type, rank=rank):
                self.assertEqual(self.service.report_hunt(PLAYER, report).score.total, points)

        with self.assertRaises(RiseArchicurtidoError):
            self.service.report_hunt(PLAYER, make_report(archicurtido, game=RISE))

    def test_global_ranking_adds_every_game(self):
        self.accounts.login(2, "beto")
        self.accounts.link(2, RISE, "Beto")
        self.accounts.link(2, WILDS, "Beto")
        self.accounts.login(3, "sin personaje")
        with database.get_connection() as conn:
            conn.execute("UPDATE characters SET rank_exp = 150")
            # Bola de lefa, rango alto: 600 del primer rango y 300 del primer subrango
            conn.execute(
                "UPDATE characters SET rank = 'BOLA_DE_LEFA', subrank = 'RANGO_ALTO', rank_exp = 10"
                " WHERE game = 'MH_RISE'"
            )
        ranking = [
            (user.discord_id, {c.game: total_points(c.rank, c.subrank, c.rank_exp) for c in characters})
            for user, characters in self.accounts.get_global_ranking()
        ]
        self.assertEqual(ranking, [(2, {RISE: 910, WILDS: 150}), (PLAYER, {WORLD: 150})])

    def test_ranking_orders_by_rank_then_points(self):
        positions = {
            PLAYER: (Ranks.PAPEL_CON_DIARREA, SubRanks.RANGO_ALTO, 1000),
            2: (Ranks.BOLA_DE_LEFA, SubRanks.RANGO_BAJO, 0),
            3: (Ranks.PAPEL_CON_DIARREA, SubRanks.RANGO_MAESTRO, 5),
            4: (Ranks.PAPEL_CON_DIARREA, SubRanks.RANGO_ALTO, 20),
        }
        for player, position in positions.items():
            if player != PLAYER:
                self.accounts.login(player, str(player))
                self.accounts.link(player, WORLD, "Cazador")
            with database.get_connection() as conn:
                conn.execute(
                    "UPDATE characters SET rank = ?, subrank = ?, rank_exp = ? WHERE user_id ="
                    " (SELECT id FROM users WHERE discord_id = ?)",
                    (*position, player),
                )
        self.accounts.link(2, RISE, "Otro")
        ranking = self.accounts.get_ranking(WORLD)
        self.assertEqual([user.discord_id for user, _ in ranking], [2, 3, PLAYER, 4])
        self.assertEqual([user.discord_id for user, _ in self.accounts.get_ranking(RISE)], [2])
        self.assertEqual(self.accounts.get_ranking(WILDS), [])

    def test_excluded_quest_is_not_saved(self):
        for name in ("Aquí no hay quien viva", "aqui no hay quien viva "):
            with self.subTest(name=name), self.assertRaises(ExcludedQuestError):
                self.service.report_hunt(PLAYER, make_report(), name)
        self.assertEqual(self.service.get_history(PLAYER), [])
        self.service.report_hunt(PLAYER, make_report(), "Otra misión")
        self.assertEqual(len(self.service.get_history(PLAYER)), 1)

    def test_rejects_invalid_reports(self):
        cases = [
            (AccountNotFoundError, 1, make_report()),
            (CharacterNotFoundError, PLAYER, make_report(game=WILDS)),
            (
                LowRankArchicurtidoError,
                PLAYER,
                make_report(HuntTypes.ARCHICURTIDO, quest_rank=SubRanks.RANGO_BAJO),
            ),
            (
                QuestRankNotAvailableError,
                PLAYER,
                make_report(game=WILDS, quest_rank=SubRanks.RANGO_MAESTRO),
            ),
        ]
        for error, player, report in cases:
            with self.subTest(error=error.__name__), self.assertRaises(error):
                self.service.report_hunt(player, report)
        self.assertEqual(self.service.get_history(PLAYER), [])


if __name__ == "__main__":
    unittest.main()
