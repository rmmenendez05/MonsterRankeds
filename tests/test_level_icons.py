"""Iconos del RC y el RM, que sustituyen a esos textos en la tarjeta de perfil."""

import unittest
import uuid
from unittest.mock import patch

from PIL import Image

import services.profile_card as profile_card
from core.constants import LEVEL_ICONS_DIR
from models.user import User
from services.level_icon import LEVEL_ICON_FILES, render_level_icon


def corners(image: Image.Image) -> list[int]:
    w, h = image.size
    return [image.getpixel(p)[3] for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))]


class LevelIconTests(unittest.TestCase):
    def test_files(self):
        self.assertEqual(LEVEL_ICON_FILES, {"RC": "hr.png", "RM": "mr.png"})
        for name in LEVEL_ICON_FILES.values():
            self.assertTrue((LEVEL_ICONS_DIR / name).is_file())

    def test_mr_file_has_no_background(self):
        with Image.open(LEVEL_ICONS_DIR / "mr.png") as image:
            self.assertEqual(corners(image.convert("RGBA")), [0, 0, 0, 0])

    def test_icons_are_square_without_background(self):
        """hr.png trae un fondo blanco: se quita al cargarlo."""
        for level in LEVEL_ICON_FILES:
            with self.subTest(level):
                icon = render_level_icon(level, 64)
                self.assertEqual((icon.size, icon.mode), ((64, 64), "RGBA"))
                self.assertEqual(corners(icon), [0, 0, 0, 0])
                self.assertGreater(sum(1 for a in icon.getchannel("A").getdata() if a), 500)


class ProfileCardTests(unittest.TestCase):
    def test_rc_and_rm_are_icons_instead_of_text(self):
        user = User(uuid.uuid4(), 1, "ana", [], activity=250)
        with (
            patch.object(profile_card, "draw_text", wraps=profile_card.draw_text) as text,
            patch.object(
                profile_card, "render_level_icon", wraps=profile_card.render_level_icon
            ) as icon,
        ):
            profile_card.render_profile_card(user, [])
        written = [call.args[2] for call in text.call_args_list]
        self.assertNotIn("RC", written)
        self.assertNotIn("RM", written)
        self.assertEqual([call.args[0] for call in icon.call_args_list], ["RC", "RM"])
        # Los números siguen: 250 de actividad son RC 13 y RM 1
        self.assertIn("13", written)
        self.assertIn("1", written)


if __name__ == "__main__":
    unittest.main()
