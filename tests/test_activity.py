import asyncio
import unittest
from unittest.mock import MagicMock

from core import database
from controller.activity_controller import ActivityController
from repository.hunt_repository import HuntRepository
from repository.user_repository import UserRepository
from services.activity import ActivityService, get_rc, get_rm
from services.hunt_service import HuntService
from services.user_service import UserService

from tests.test_hunt_service import PLAYER, WORLD, DatabaseTestCase
from tests.test_ranking import make_report


class LevelTests(unittest.TestCase):
    def test_rc_goes_up_every_20_points(self):
        self.assertEqual([get_rc(n) for n in (0, 19, 20, 179, 180)], [1, 1, 2, 9, 10])

    def test_every_10_rc_give_one_rm(self):
        levels = {get_rc(n): get_rm(n) for n in range(0, 600, 20)}
        self.assertEqual({rc: levels[rc] for rc in (1, 9, 10, 19, 20, 30)},
                         {1: 0, 9: 0, 10: 1, 19: 1, 20: 2, 30: 3})


class ActivityTests(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        database.init_database()
        self.users = UserRepository()
        self.accounts = UserService(self.users)
        self.accounts.login(PLAYER, "ana")
        self.now = 0
        self.service = ActivityService(self.users, clock=lambda: self.now)

    def activity(self) -> int:
        return self.users.get_by_discord_id(PLAYER).activity

    def test_messages_count_once_per_minute(self):
        for self.now in (0, 1, 59, 60, 61, 120):
            self.service.record_message(PLAYER)
        self.assertEqual(self.activity(), 3)

    def test_people_without_account_are_ignored(self):
        self.service.record_message(999)
        self.assertIsNone(self.users.get_by_discord_id(999))

    def test_hunts_add_activity(self):
        self.accounts.link(PLAYER, WORLD, "Ana")
        result = HuntService(self.users, HuntRepository()).report_hunt(PLAYER, make_report())
        self.assertEqual((self.activity(), result.user.activity), (5, 5))

    def test_ignores_bots_and_private_messages(self):
        bot = MagicMock()
        ActivityController(self.service).register(bot)
        on_message = bot.event.call_args.args[0]
        for is_bot, guild, expected in ((True, True, 0), (False, None, 0), (False, True, 1)):
            message = MagicMock(guild=guild)
            message.author.bot, message.author.id = is_bot, PLAYER
            asyncio.run(on_message(message))
            self.assertEqual(self.activity(), expected)

    def test_old_databases_get_the_column(self):
        with database.get_connection() as conn:
            conn.execute("ALTER TABLE users DROP COLUMN activity")
        database.init_database()
        database.init_database()
        self.assertEqual(self.activity(), 0)


if __name__ == "__main__":
    unittest.main()
