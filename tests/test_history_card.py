"""Tarjeta del historial: la estrella del rango de la misión, con un aura según la dificultad."""

import unittest
from unittest.mock import patch
import uuid
from datetime import UTC, datetime
from io import BytesIO

from PIL import Image, ImageColor

from models.hunt import Hunt, HuntTypes
from models.user import MonsterHunterGames, SubRanks
from services.card_drawing import PANEL
from services.history_card import (
    ARCHICURTIDO_AURA,
    AURA_SIZE,
    CURTIDO_AURA,
    HEADER,
    ICON,
    MARGIN,
    ROW_HEIGHT,
    aura_color,
    hunt_details,
    hunt_title,
    render_history_card,
)
import services.history_card as history_card

from tests.test_ranking import make_report

WORLD, RISE, WILDS = MonsterHunterGames
NORMAL, CURTIDO, ARCHICURTIDO = HuntTypes
BAJO, ALTO, MAESTRO = SubRanks


def report(hunt_type=NORMAL, game=WORLD, **changes):
    return make_report(hunt_type, game=game, **changes)


def hunt(hunt_report, points=0) -> Hunt:
    return Hunt(uuid.uuid4(), uuid.uuid4(), hunt_report, points, datetime(2026, 12, 22, tzinfo=UTC))


class AuraColorTests(unittest.TestCase):
    def test_curtido_is_purple_and_archicurtido_pink(self):
        self.assertIsNone(aura_color(report(NORMAL)))
        self.assertEqual(aura_color(report(CURTIDO)), CURTIDO_AURA)
        self.assertEqual(aura_color(report(ARCHICURTIDO)), ARCHICURTIDO_AURA)
        self.assertEqual(aura_color(report(CURTIDO, WILDS)), CURTIDO_AURA)

    def test_rise_has_no_aura(self):
        """En Rise no hay curtidos ni archicurtidos de verdad: son afligidos, Apex y Risen."""
        for hunt_type in (CURTIDO, ARCHICURTIDO):
            with self.subTest(hunt_type):
                self.assertIsNone(aura_color(report(hunt_type, RISE, quest_rank=MAESTRO)))


class TextTests(unittest.TestCase):
    def test_title_has_the_quest_rank_and_the_number_of_monsters(self):
        self.assertEqual(hunt_title(report()), "Rango alto, 1 monstruo")
        self.assertEqual(hunt_title(report(quest_rank=MAESTRO, monsters=3)), "Rango maestro, 3 monstruos")

    def test_details(self):
        curtido = hunt(report(CURTIDO))
        self.assertEqual(hunt_details(curtido, show_game=True), ["22/12/2026", "curtido", "World"])
        self.assertEqual(hunt_details(curtido, show_game=False), ["22/12/2026", "curtido"])


class RenderTests(unittest.TestCase):
    def glow_around_icon(self, hunt_report) -> tuple[int, int]:
        """Rojo y azul que el aura añade al fondo, a la izquierda del icono de la primera fila."""
        image = Image.open(BytesIO(render_history_card([hunt(hunt_report)], 1)))
        left = MARGIN + 20
        icon_y = HEADER + (ROW_HEIGHT - ICON) // 2
        panel = ImageColor.getrgb(PANEL)
        red = blue = 0
        for x in range(left - AURA_SIZE, left):
            for y in range(icon_y, icon_y + ICON):
                pixel = image.getpixel((x, y))
                red += pixel[0] - panel[0]
                blue += pixel[2] - panel[2]
        return red, blue

    def test_normal_has_nothing_around(self):
        self.assertEqual(self.glow_around_icon(report(NORMAL)), (0, 0))

    def test_the_aura_has_its_color(self):
        # El aura se funde con el fondo: lo que cuenta es cuánto rojo y azul le añade.
        # El morado añade más azul que rojo, y el rosa al revés
        for hunt_type, more_red in ((CURTIDO, False), (ARCHICURTIDO, True)):
            with self.subTest(hunt_type):
                red, blue = self.glow_around_icon(report(hunt_type))
                self.assertGreater(red + blue, 0)
                self.assertEqual(red > blue, more_red)

    def test_the_icon_is_the_star_of_the_quest_rank(self):
        hunts = [hunt(report(quest_rank=rank)) for rank in SubRanks]
        with patch.object(
            history_card, "render_rank_star", wraps=history_card.render_rank_star
        ) as star:
            render_history_card(hunts, len(hunts))
        self.assertEqual([call.args[0] for call in star.call_args_list], list(SubRanks))


if __name__ == "__main__":
    unittest.main()
