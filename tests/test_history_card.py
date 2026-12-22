"""Tarjeta del historial: el icono lleva un aura según la dificultad de la caza."""

import unittest
from unittest.mock import patch
import uuid
from datetime import UTC, datetime
from io import BytesIO

from PIL import Image, ImageColor

from models.hunt import Hunt, HuntTypes, Weapons
from models.user import MonsterHunterGames
from services.card_drawing import PANEL
from services.history_card import (
    ARCHICURTIDO_AURA,
    CURTIDO_AURA,
    HEADER,
    ICON,
    MARGIN,
    ROW_HEIGHT,
    aura_color,
    hunt_details,
    render_history_card,
)
import services.history_card as history_card

from tests.test_ranking import make_report

WORLD, RISE, WILDS = MonsterHunterGames
NORMAL, CURTIDO, ARCHICURTIDO = HuntTypes


def report(hunt_type=NORMAL, monster="Rathalos", game=WORLD):
    return make_report(hunt_type, monster=monster, game=game)


class AuraColorTests(unittest.TestCase):
    def test_curtido_is_purple_and_archicurtido_pink(self):
        self.assertIsNone(aura_color(report(NORMAL)))
        self.assertEqual(aura_color(report(CURTIDO)), CURTIDO_AURA)
        self.assertEqual(aura_color(report(ARCHICURTIDO)), ARCHICURTIDO_AURA)
        self.assertEqual(aura_color(report(CURTIDO, "Rey Dau", WILDS)), CURTIDO_AURA)

    def test_monsters_with_fixed_difficulty_have_no_aura(self):
        for monster, game in (
            ("Fatalis", WORLD),
            ("Alatreon", WORLD),
            ("Safi'jiiva", WORLD),
            ("Kulve Taroth", WORLD),
            ("Gogmazios", WILDS),
        ):
            with self.subTest(monster):
                self.assertIsNone(aura_color(report(ARCHICURTIDO, monster, game)))

    def test_rise_has_no_aura(self):
        """En Rise no hay curtidos ni archicurtidos de verdad: son afligidos, Apex y Risen."""
        for hunt_type, monster in (
            (CURTIDO, "Magnamalo"),
            (CURTIDO, "Apex Zinogre"),
            (ARCHICURTIDO, "Risen Teostra"),
        ):
            with self.subTest(monster):
                self.assertIsNone(aura_color(report(hunt_type, monster, RISE)))


class RenderTests(unittest.TestCase):
    def glow_next_to_icon(self, hunt_report) -> tuple[int, int, int]:
        """Color justo a la izquierda del icono de la primera fila."""
        hunt = Hunt(uuid.uuid4(), uuid.uuid4(), hunt_report, 0, datetime.now(UTC))
        image = Image.open(BytesIO(render_history_card([hunt], 1)))
        icon_y = HEADER + (ROW_HEIGHT - ICON) // 2
        return image.getpixel((MARGIN + 20 - 3, icon_y + ICON // 2))[:3]

    def test_normal_has_nothing_around(self):
        self.assertEqual(self.glow_next_to_icon(report(NORMAL)), ImageColor.getrgb(PANEL))

    def test_the_aura_has_its_color(self):
        # El aura se funde con el fondo: lo que cuenta es cuánto rojo y azul le añade.
        # El morado añade más azul que rojo, y el rosa al revés
        for hunt_type, more_red in ((CURTIDO, False), (ARCHICURTIDO, True)):
            with self.subTest(hunt_type):
                pixel = self.glow_next_to_icon(report(hunt_type))
                red, _, blue = (a - b for a, b in zip(pixel, ImageColor.getrgb(PANEL)))
                self.assertGreater(red + blue, 0)
                self.assertEqual(red > blue, more_red)

    def test_exceptions_are_drawn_without_aura(self):
        pixel = self.glow_next_to_icon(report(ARCHICURTIDO, "Fatalis"))
        self.assertEqual(pixel, ImageColor.getrgb(PANEL))


class WeaponTests(unittest.TestCase):
    def hunt(self, weapon) -> Hunt:
        hunt_report = make_report(CURTIDO, weapon=weapon)
        return Hunt(uuid.uuid4(), uuid.uuid4(), hunt_report, 80, datetime(2026, 12, 22, tzinfo=UTC))

    def test_details_name_the_weapon(self):
        details = hunt_details(self.hunt(Weapons.ESPADA_Y_ESCUDO), show_game=True)
        self.assertEqual(details, ["22/12/2026", "curtido", "World", "espada y escudo"])

    def test_old_hunts_without_weapon(self):
        self.assertEqual(
            hunt_details(self.hunt(None), show_game=False), ["22/12/2026", "curtido"]
        )

    def test_weapon_icon_is_drawn(self):
        with patch.object(
            history_card, "render_weapon_icon", wraps=history_card.render_weapon_icon
        ) as icon:
            render_history_card([self.hunt(Weapons.ARCO), self.hunt(None)], 2)
        self.assertEqual([call.args[0] for call in icon.call_args_list], [Weapons.ARCO])


if __name__ == "__main__":
    unittest.main()
