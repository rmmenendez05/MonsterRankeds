"""Monstruo más cazado y arma más usada de cada juego, para la tarjeta de perfil."""

import unittest
import uuid
from datetime import UTC, datetime

from core.constants import WEAPON_ICONS_DIR
from models.hunt import Hunt, Weapons
from models.user import MonsterHunterGames
from services.hunt_stats import Favorites, get_favorites
from services.weapon_icon import WEAPON_ICON_FILES, render_weapon_icon

from tests.test_ranking import make_report

WORLD, RISE, WILDS = MonsterHunterGames


def hunt(monster="Rathian", weapon=Weapons.ESPADA_LARGA, game=WORLD, **changes) -> Hunt:
    report = make_report(game=game, monster=monster, weapon=weapon, **changes)
    return Hunt(uuid.uuid4(), uuid.uuid4(), report, 0, datetime.now(UTC))


class FavoritesTests(unittest.TestCase):
    def test_no_hunts(self):
        self.assertEqual(get_favorites([]), {})

    def test_most_hunted_monster_and_most_used_weapon(self):
        hunts = [
            hunt("Rathian", Weapons.ARCO),
            hunt("Diablos", Weapons.MARTILLO),
            hunt("Diablos", Weapons.MARTILLO),
        ]
        self.assertEqual(get_favorites(hunts), {WORLD: Favorites("Diablos", Weapons.MARTILLO)})

    def test_each_game_has_its_own(self):
        hunts = [hunt("Rathian", Weapons.ARCO), hunt("Rey Dau", Weapons.LANZA, game=WILDS)]
        self.assertEqual(
            get_favorites(hunts),
            {WORLD: Favorites("Rathian", Weapons.ARCO), WILDS: Favorites("Rey Dau", Weapons.LANZA)},
        )

    def test_extra_monsters_count_as_hunted(self):
        hunts = [
            hunt("Rathian", extra_monsters=["Diablos"]),
            hunt("Diablos"),
            hunt("Rathian", extra_monsters=["Diablos"]),
        ]
        self.assertEqual(get_favorites(hunts)[WORLD].monster, "Diablos")

    def test_defeats_do_not_count_as_hunted_but_the_weapon_was_used(self):
        hunts = [
            hunt("Rathian", Weapons.ARCO),
            hunt("Diablos", Weapons.MARTILLO, won=False),
            hunt("Diablos", Weapons.MARTILLO, won=False),
        ]
        self.assertEqual(get_favorites(hunts), {WORLD: Favorites("Rathian", Weapons.MARTILLO)})

    def test_only_defeats(self):
        hunts = [hunt("Diablos", Weapons.MARTILLO, won=False)]
        self.assertEqual(get_favorites(hunts), {WORLD: Favorites(None, Weapons.MARTILLO)})

    def test_old_hunts_without_weapon(self):
        hunts = [hunt("Rathian", None), hunt("Rathian", None)]
        self.assertEqual(get_favorites(hunts), {WORLD: Favorites("Rathian", None)})
        hunts.append(hunt("Diablos", Weapons.ARCO))
        self.assertEqual(get_favorites(hunts), {WORLD: Favorites("Rathian", Weapons.ARCO)})

    def test_tie_goes_to_the_most_used_in_other_games(self):
        hunts = [
            hunt("Rathian", Weapons.ARCO),
            hunt("Rathalos", Weapons.MARTILLO),
            # En Rise se ha usado más el martillo y se ha cazado más a Rathalos
            hunt("Rathalos", Weapons.MARTILLO, game=RISE),
            hunt("Rathalos", Weapons.MARTILLO, game=RISE),
            hunt("Rathian", Weapons.ARCO, game=RISE),
        ]
        self.assertEqual(get_favorites(hunts)[WORLD], Favorites("Rathalos", Weapons.MARTILLO))

    def test_other_games_are_added_up(self):
        hunts = [
            hunt("Rathian", Weapons.ARCO),
            hunt("Rathalos", Weapons.MARTILLO),
            hunt("Rathian", Weapons.ARCO, game=RISE),
            hunt("Rathalos", Weapons.MARTILLO, game=WILDS),
            hunt("Rathalos", Weapons.MARTILLO, game=WILDS),
        ]
        self.assertEqual(get_favorites(hunts)[WORLD], Favorites("Rathalos", Weapons.MARTILLO))

    def test_tie_everywhere_goes_in_alphabetical_order(self):
        # Por el nombre que se ve: «Arco» va antes que «Martillo» y «Ébano» antes que «Fatalis»
        hunts = [
            hunt("Fatalis", Weapons.MARTILLO),
            hunt("Rathian", Weapons.ARCO),
            hunt("Ébano", Weapons.BALLESTA_LIGERA),
        ]
        favorites = get_favorites(hunts)[WORLD]
        self.assertEqual(favorites, Favorites("Ébano", Weapons.ARCO))


class WeaponTests(unittest.TestCase):
    def test_there_are_fourteen_weapons(self):
        self.assertEqual(len(Weapons), 14)

    def test_every_weapon_has_an_icon(self):
        self.assertEqual(WEAPON_ICON_FILES.keys(), set(Weapons))
        for weapon, name in WEAPON_ICON_FILES.items():
            with self.subTest(weapon):
                self.assertTrue((WEAPON_ICONS_DIR / name).is_file())

    def test_icons_have_no_background(self):
        """Algunos PNG traen un fondo blanco: sobre la tarjeta oscura se vería un cuadrado."""
        for weapon in Weapons:
            with self.subTest(weapon):
                icon = render_weapon_icon(weapon, 64)
                self.assertEqual(icon.size, (64, 64))
                for corner in ((0, 0), (63, 0), (0, 63), (63, 63)):
                    self.assertEqual(icon.getpixel(corner)[3], 0)
                # Y el dibujo sigue ahí
                self.assertGreater(sum(1 for a in icon.getchannel("A").getdata() if a), 200)


if __name__ == "__main__":
    unittest.main()
