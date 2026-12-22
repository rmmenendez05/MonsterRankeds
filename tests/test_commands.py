"""Una clase por comando. Si añades un comando sin su clase, falla CoverageTests."""

import unittest
from unittest.mock import patch

from core import database
from models.hunt import Weapons
from services.hunt_stats import Favorites
from main import MonsterRankedsBot, register_commands

from tests.command_test_case import ANA, BETO, CommandTestCase

NO_ACCOUNT = "Todavía no tienes cuenta. Usa `/login` para crearla."
HUNT = {
    "juego": "MH_WORLD",
    "monstruo": "Azure Rathalos",
    "dificultad": "NORMAL",
    "rango": "RANGO_ALTO",
    "victoria": True,
    "desmayos": 0,
    "solear": False,
    "arma": "ESPADA_LARGA",
}


class CoverageTests(unittest.TestCase):
    def test_every_command_has_tests(self):
        bot = MonsterRankedsBot()
        register_commands(bot)
        registered = {command.name for command in bot.tree.get_commands()}
        tested = {
            test_class.command
            for test_class in CommandTestCase.__subclasses__()
            if unittest.defaultTestLoader.getTestCaseNames(test_class)
        }
        self.assertEqual(registered, tested)


class GameOptionTests(unittest.TestCase):
    def test_games_are_shown_with_their_full_title(self):
        titles = ["Monster Hunter: World", "Monster Hunter Rise", "Monster Hunter Wilds"]
        bot = MonsterRankedsBot()
        register_commands(bot)
        found = {}
        for command in bot.tree.get_commands():
            for option in command.to_dict(bot.tree)["options"]:
                if option["name"] == "juego":
                    found[command.name] = [choice["name"] for choice in option["choices"]]
        expected = dict.fromkeys(("hunt", "history", "stats", "link"), titles)
        self.assertEqual(found, expected | {"ranking": ["Todos los juegos", *titles]})


class PingTests(CommandTestCase):
    command = "ping"

    def test_answers(self):
        reply = self.run_command()
        self.assertIn("¡Pong!", reply.text)
        self.assertTrue(reply.ephemeral)


class LoginTests(CommandTestCase):
    command = "login"

    def test_first_time_welcomes(self):
        reply = self.run_command()
        self.assertEqual(reply.embed.title, "¡Bienvenido a MonsterRankeds!")
        self.assertIn(f"<@{ANA}>", reply.embed.description)

    def test_second_time_is_rejected(self):
        self.run_command()
        reply = self.run_command()
        self.assertEqual(reply.text, "No puedes usar `/login`: ya tienes una cuenta.")


class LinkTests(CommandTestCase):
    command = "link"

    def test_needs_an_account(self):
        reply = self.run_command(juego="MH_WORLD", nombre="Ana")
        self.assertEqual(reply.text, NO_ACCOUNT)

    def test_links_in_every_game(self):
        self.run_command("login")
        for game, title in (
            ("MH_WORLD", "Monster Hunter: World"),
            ("MH_RISE", "Monster Hunter Rise"),
            ("MH_WILDS", "Monster Hunter Wilds"),
        ):
            with self.subTest(game):
                reply = self.run_command(juego=game, nombre="Ana")
                self.assertIn("¡Personaje vinculado!", reply.text)
                self.assertIn(title, reply.text)
                self.assertIsNotNone(reply.image)


class ProfileTests(CommandTestCase):
    command = "profile"

    def test_needs_an_account(self):
        self.assertEqual(self.run_command().text, NO_ACCOUNT)

    def test_shows_your_own_profile(self):
        self.run_command("login")
        reply = self.run_command()
        self.assertEqual(reply.text, f"Perfil de <@{ANA}>")
        self.assertIsNotNone(reply.image)

    def test_shows_another_player(self):
        self.run_command("login", by=BETO)
        self.run_command("link", by=BETO, juego="MH_WILDS", nombre="Beto")
        reply = self.run_command(usuario=BETO)
        self.assertEqual(reply.text, f"Perfil de <@{BETO}>")
        self.assertIsNotNone(reply.image)

    def test_card_shows_favorite_monster_and_weapon(self):
        self.run_command("login")
        self.run_command("link", juego="MH_WORLD", nombre="Ana")
        self.run_command("link", juego="MH_RISE", nombre="Ana")
        self.run_command("hunt", **HUNT | {"arma": "ARCO"})
        self.run_command("hunt", **HUNT | {"monstruo": "Rathian", "arma": "ARCO"})
        self.run_command("hunt", **HUNT | {"monstruo": "Rathian", "arma": "MARTILLO"})
        favorites = self.favorites_on_card()
        self.assertEqual(favorites, {"MH_WORLD": Favorites("Rathian", Weapons.ARCO)})

    def test_card_shows_the_icon_of_the_favorite_monster(self):
        import services.profile_card as profile_card

        self.run_command("login")
        self.run_command("link", juego="MH_WORLD", nombre="Ana")
        self.run_command("hunt", **HUNT | {"monstruo": "Diablos"})
        with patch.object(
            profile_card, "render_monster_icon", wraps=profile_card.render_monster_icon
        ) as icon:
            self.run_command()
        self.assertEqual(icon.call_args.args[:2], ("MH_WORLD", "Diablos"))

    def test_card_without_hunts(self):
        self.run_command("login")
        self.run_command("link", juego="MH_WORLD", nombre="Ana")
        self.assertEqual(self.favorites_on_card(), {})

    def favorites_on_card(self, **options) -> dict:
        import controller.responses as responses

        with patch.object(
            responses, "render_profile_card", wraps=responses.render_profile_card
        ) as render:
            self.assertIsNotNone(self.run_command(**options).image)
        return render.call_args.kwargs["favorites"]

    def test_other_player_without_account(self):
        reply = self.run_command(usuario=BETO)
        self.assertEqual(reply.text, f"<@{BETO}> todavía no tiene cuenta.")


class HuntTests(CommandTestCase):
    command = "hunt"

    def link(self, game="MH_WORLD"):
        self.run_command("login")
        self.run_command("link", juego=game, nombre="Ana")

    def test_needs_an_account(self):
        self.assertEqual(self.run_command(**HUNT).text, NO_ACCOUNT)

    def test_needs_a_character(self):
        self.run_command("login")
        self.assertIn("No tienes personaje", self.run_command(**HUNT).text)

    def test_win_adds_points(self):
        self.link()
        reply = self.run_command(**HUNT)
        self.assertIn("En grupo, 0 desmayos, con espada larga", reply.text)
        self.assertIn("**Total: +40 puntos**", reply.text)
        self.assertIsNotNone(reply.image)

    def test_optional_bonuses(self):
        self.link()
        hunt = HUNT | {"dificultad": "CURTIDO", "solear": True}
        reply = self.run_command(**hunt, monstruo_2="rathian")
        # 80 × (1 + 2 + 1,3): un segundo monstruo da la bonificación de varios objetivos
        self.assertIn("**Azure Rathalos, Rathian** (curtido): victoria", reply.text)
        self.assertIn("En solitario, 0 desmayos", reply.text)
        self.assertIn("Caza: 80 × 4,3 = +344", reply.text)
        self.assertIn("Subes a", reply.text)

    def test_options(self):
        bot = MonsterRankedsBot()
        register_commands(bot)
        definition = bot.tree.get_command("hunt").to_dict(bot.tree)
        names = [option["name"] for option in definition["options"]]
        self.assertIn("solear", names)
        self.assertNotIn("solitario", names)
        self.assertNotIn("varios_objetivos", names)
        weapon = next(o for o in definition["options"] if o["name"] == "arma")
        self.assertTrue(weapon["required"])
        choices = {choice["name"]: choice["value"] for choice in weapon["choices"]}
        self.assertEqual(len(choices), 14)
        self.assertEqual(choices["Espada larga"], "ESPADA_LARGA")
        self.assertEqual(choices["Espada y escudo"], "ESPADA_Y_ESCUDO")
        extras = {o["name"]: o for o in definition["options"] if o["name"].startswith("monstruo_")}
        self.assertEqual(list(extras), ["monstruo_2", "monstruo_3", "monstruo_4"])
        for option in extras.values():
            self.assertFalse(option.get("required", False))
            self.assertTrue(option["autocomplete"])

    def test_up_to_four_monsters_count_as_one_bonus(self):
        self.link()
        extras = {"monstruo_2": "Rathian", "monstruo_3": "Diablos", "monstruo_4": "Rathian"}
        reply = self.run_command(**HUNT | extras)
        # 40 × (1 + 1,3): la bonificación es la misma con 2 que con 4 monstruos
        self.assertIn("**Azure Rathalos, Rathian, Diablos, Rathian** (normal)", reply.text)
        self.assertIn("**Total: +92 puntos**", reply.text)
        reply = self.run_command(**HUNT | {"monstruo_3": "Diablos"})
        self.assertIn("**Azure Rathalos, Diablos** (normal)", reply.text)
        self.assertIn("**Total: +92 puntos**", reply.text)

    def test_defeat_takes_points(self):
        self.link()
        reply = self.run_command(**HUNT | {"victoria": False, "desmayos": 1})
        self.assertIn("**Total: -160 puntos**", reply.text)

    def test_top_rank_explains_why_a_hunt_does_not_count(self):
        self.link()
        with database.get_connection() as conn:
            conn.execute("UPDATE characters SET rank = 'FA_DE_RAJANG'")
        reply = self.run_command(**HUNT)
        self.assertIn("**Total: 0 puntos.** En Fa de rajang solo cuentan", reply.text)
        self.assertNotIn("+40", reply.text)
        reply = self.run_command(**HUNT | {"rango": "RANGO_MAESTRO"})
        self.assertIn("**Total: +60 puntos**", reply.text)

    def test_rejected_hunts_are_explained_and_not_saved(self):
        self.link()
        cases = (
            ({"mision": "Aquí no hay quien viva"}, "no vale para el ranked"),
            ({"monstruo": "Pikachu"}, "no está en Monster Hunter: World"),
            ({"monstruo_2": "Pikachu"}, "no está en Monster Hunter: World"),
            ({"monstruo_4": "Rey Dau"}, "no está en Monster Hunter: World"),
            ({"juego": "MH_WILDS", "monstruo": "Rey Dau", "rango": "RANGO_MAESTRO"},
             "todavía no tiene rango maestro"),
            ({"juego": "MH_RISE", "monstruo": "Rathalos", "dificultad": "CURTIDO"},
             "curtido significa afligido"),
            ({"juego": "MH_RISE", "monstruo": "Rathalos", "dificultad": "ARCHICURTIDO"},
             "no puede ser archicurtido"),
            ({"dificultad": "ARCHICURTIDO", "rango": "RANGO_BAJO"},
             "No hay archicurtidos de rango bajo"),
        )
        for changes, expected in cases:
            with self.subTest(expected):
                self.assertIn(expected, self.run_command(**HUNT | changes).text)
        self.assertIn("Todavía no hay cazas", self.run_command("history").text)

    def test_monster_autocomplete(self):
        self.assertIn("Fatalis", self.autocomplete("monstruo", juego="MH_WORLD", monstruo="fata"))
        self.assertEqual(self.autocomplete("monstruo", juego="MH_WILDS", monstruo="fatalis"), [])
        # Discord no admite más de 25 sugerencias
        self.assertEqual(len(self.autocomplete("monstruo", monstruo="")), 25)
        for extra in ("monstruo_2", "monstruo_3", "monstruo_4"):
            with self.subTest(extra):
                found = self.autocomplete(extra, juego="MH_WORLD", **{extra: "fata"})
                self.assertIn("Fatalis", found)


class HistoryTests(CommandTestCase):
    command = "history"

    def test_needs_an_account(self):
        self.assertEqual(self.run_command().text, NO_ACCOUNT)

    def history_card(self, **options) -> tuple[str, list]:
        """Texto de la respuesta y cazas que se dibujan en la tarjeta."""
        import controller.hunt_controller as hunt_controller

        with patch.object(
            hunt_controller, "render_history_card", wraps=hunt_controller.render_history_card
        ) as render:
            reply = self.run_command(**options)
        self.assertIsNotNone(reply.image)
        self.assertTrue(reply.ephemeral)
        hunts = render.call_args.args[0]
        return reply.text, [(h.report.monsters, h.points) for h in hunts]

    def test_lists_hunts_of_the_chosen_game(self):
        self.run_command("login")
        self.assertIn("Todavía no hay cazas", self.run_command().text)
        self.run_command("link", juego="MH_WORLD", nombre="Ana")
        self.run_command("hunt", **HUNT)
        for options in ({}, {"juego": "MH_WORLD"}):
            text, hunts = self.history_card(**options)
            self.assertEqual(text, "Tus últimas cazas: 1 de 1")
            self.assertEqual(hunts, [(["Azure Rathalos"], 40)])
        self.run_command("hunt", **HUNT | {"monstruo_2": "Rathian"})
        text, hunts = self.history_card()
        self.assertEqual(hunts, [(["Azure Rathalos", "Rathian"], 92), (["Azure Rathalos"], 40)])
        self.assertIn("Todavía no hay cazas", self.run_command(juego="MH_RISE").text)

    def test_shows_the_icon_of_each_monster(self):
        import services.history_card as history_card

        self.run_command("login")
        self.run_command("link", juego="MH_WORLD", nombre="Ana")
        self.run_command("hunt", **HUNT | {"monstruo": "Diablos"})
        with patch.object(
            history_card, "render_monster_icon", wraps=history_card.render_monster_icon
        ) as icon:
            self.history_card()
        self.assertEqual(icon.call_args.args[:2], ("MH_WORLD", "Diablos"))

    def test_shows_only_the_last_ten(self):
        self.run_command("login")
        self.run_command("link", juego="MH_WORLD", nombre="Ana")
        for _ in range(12):
            self.run_command("hunt", **HUNT)
        text, hunts = self.history_card()
        self.assertEqual(text, "Tus últimas cazas: 10 de 12")
        self.assertEqual(len(hunts), 10)


class StatsTests(CommandTestCase):
    command = "stats"

    def test_needs_an_account(self):
        self.assertEqual(self.run_command().text, NO_ACCOUNT)

    def test_adds_up_hunts(self):
        self.run_command("login")
        self.assertIn("Todavía no hay cazas", self.run_command().text)
        self.run_command("link", juego="MH_WORLD", nombre="Ana")
        self.run_command("hunt", **HUNT)
        self.run_command("hunt", **HUNT | {"victoria": False, "desmayos": 1})
        for options in ({}, {"juego": "MH_WORLD"}):
            embed = self.run_command(**options).embed
            values = {item.name: item.value for item in embed.fields}
            self.assertEqual(values["Cazas"], "2")
            self.assertEqual(values["Victorias"], "1 (50%)")
            self.assertEqual(values["Puntos totales"], "-120")


class RankingTests(CommandTestCase):
    command = "ranking"

    def test_every_option_without_players(self):
        for option in ("ALL", "MH_WORLD", "MH_RISE", "MH_WILDS"):
            with self.subTest(option):
                reply = self.run_command(juego=option)
                self.assertIn("Todavía no hay nadie en este ranking", reply.text)

    def test_shows_an_image_to_everyone(self):
        for player in (ANA, BETO):
            self.run_command("login", by=player)
            self.run_command("link", by=player, juego="MH_WORLD", nombre="Cazador")
        for option in ("ALL", "MH_WORLD"):
            with self.subTest(option):
                reply = self.run_command(juego=option)
                self.assertIsNotNone(reply.image)
                self.assertFalse(reply.ephemeral)


if __name__ == "__main__":
    unittest.main()
