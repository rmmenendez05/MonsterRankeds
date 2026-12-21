import unittest
from unittest.mock import patch

from PIL import ImageFont

from services.card_drawing import load_font


class FontTests(unittest.TestCase):
    def test_server_without_fonts_can_draw_spanish(self):
        truetype = ImageFont.truetype

        def only_bundled(font, *args):
            if isinstance(font, str):
                raise OSError("fuente no instalada")
            return truetype(font, *args)

        with patch.object(ImageFont, "truetype", only_bundled):
            for bold in (False, True):
                font = load_font(30, bold)
                missing = bytes(font.getmask("\uffff"))
                for char in "áéíóúüñÁÉÍÓÚÑ¡¿…×":
                    self.assertNotEqual(bytes(font.getmask(char)), missing, char)


if __name__ == "__main__":
    unittest.main()
