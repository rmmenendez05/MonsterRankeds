"""Iconos de los monstruos: descargados de la wiki de Fandom y guardados en src/icons/monster."""

import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from urllib.error import URLError

from PIL import Image

from core.constants import MONSTER_ICONS_DIR
from models.monster import MONSTERS
from models.user import MonsterHunterGames
from services.monster_icon import monster_icon_path, render_monster_icon
from services.monster_wiki import download_icons, fetch_from_wiki, wiki_file_titles

WORLD, RISE, WILDS = MonsterHunterGames


def make_png(color="#c04040") -> bytes:
    buffer = BytesIO()
    Image.new("RGBA", (128, 100), color).save(buffer, "PNG")
    return buffer.getvalue()


class IconFileTests(unittest.TestCase):
    def test_icons_live_in_icons_monster(self):
        self.assertEqual(MONSTER_ICONS_DIR.parent.name, "icons")
        self.assertEqual(MONSTER_ICONS_DIR.name, "monster")
        self.assertEqual(
            monster_icon_path(WORLD, "Safi'jiiva"), MONSTER_ICONS_DIR / "MH_WORLD" / "Safi_jiiva.png"
        )

    def test_every_monster_has_its_icon(self):
        """Si se añade un monstruo, hay que volver a ejecutar tools/download_monster_icons.py."""
        for game, monsters in MONSTERS.items():
            for monster in monsters:
                with self.subTest(game=game, monster=monster):
                    self.assertTrue(monster_icon_path(game, monster).is_file())

    def test_icon_is_square_and_transparent_around(self):
        icon = render_monster_icon(WILDS, "Rey Dau", 64)
        self.assertEqual((icon.size, icon.mode), ((64, 64), "RGBA"))

    def test_unknown_monster_has_no_icon(self):
        self.assertIsNone(render_monster_icon(WORLD, "Pikachu", 64))


class DownloadTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.calls = []

    def fetch(self, game, monster):
        self.calls.append((game, monster))
        return None if monster == "Nadie" else make_png()

    def test_downloads_every_monster_of_every_game(self):
        monsters = {WORLD: ("Rathalos", "Safi'jiiva"), WILDS: ("Rathalos",)}
        missing = download_icons(self.folder, monsters, self.fetch)
        self.assertEqual(missing, [])
        saved = sorted(p.relative_to(self.folder).as_posix() for p in self.folder.rglob("*.png"))
        self.assertEqual(
            saved, ["MH_WILDS/Rathalos.png", "MH_WORLD/Rathalos.png", "MH_WORLD/Safi_jiiva.png"]
        )

    def test_icons_already_saved_are_not_downloaded_again(self):
        download_icons(self.folder, {WORLD: ("Rathalos",)}, self.fetch)
        download_icons(self.folder, {WORLD: ("Rathalos", "Diablos")}, self.fetch)
        self.assertEqual(self.calls, [(WORLD, "Rathalos"), (WORLD, "Diablos")])

    def test_reports_what_could_not_be_downloaded(self):
        missing = download_icons(self.folder, {WORLD: ("Nadie", "Rathalos")}, self.fetch)
        self.assertEqual(missing, [(WORLD, "Nadie")])
        self.assertEqual(len(list(self.folder.rglob("*.png"))), 1)

    def test_broken_downloads_are_not_saved(self):
        missing = download_icons(self.folder, {WORLD: ("Rathalos",)}, lambda g, m: b"roto")
        self.assertEqual(missing, [(WORLD, "Rathalos")])
        self.assertEqual(list(self.folder.rglob("*.png")), [])


class WikiTests(unittest.TestCase):
    def test_file_names_follow_the_wiki(self):
        # Primero la expansión, que tiene a todos los del juego base y alguno más
        self.assertEqual(
            wiki_file_titles(WORLD, "Safi'jiiva"),
            ["File:MHWI-Safi'jiiva Icon.png", "File:MHW-Safi'jiiva Icon.png"],
        )
        self.assertEqual(
            wiki_file_titles(RISE, "Magnamalo"),
            ["File:MHRS-Magnamalo Icon.png", "File:MHRise-Magnamalo Icon.png"],
        )
        self.assertEqual(wiki_file_titles(WILDS, "Rey Dau"), ["File:MHWilds-Rey Dau Icon.png"])

    def test_downloads_the_first_file_that_exists(self):
        requests = []
        answer = {
            "query": {
                "pages": [
                    # La API no respeta el orden pedido
                    {
                        "title": "File:MHW-Diablos Icon.png",
                        "imageinfo": [{"thumburl": "https://static.example/diablos.png"}],
                    },
                    {"title": "File:MHWI-Diablos Icon.png", "missing": True},
                ]
            }
        }

        def open_url(url):
            requests.append(url)
            return json.dumps(answer).encode() if "api.php" in url else make_png()

        self.assertEqual(fetch_from_wiki(WORLD, "Diablos", open_url), make_png())
        self.assertIn("monsterhunter.fandom.com/api.php", requests[0])
        self.assertEqual(requests[1], "https://static.example/diablos.png")

    def test_nothing_found(self):
        answer = {"query": {"pages": [{"title": "File:MHWilds-Nadie Icon.png", "missing": True}]}}
        self.assertIsNone(fetch_from_wiki(WILDS, "Nadie", lambda url: json.dumps(answer).encode()))

    def test_network_errors_return_none(self):
        def offline(url):
            raise URLError("sin conexión")

        self.assertIsNone(fetch_from_wiki(WORLD, "Diablos", offline))


if __name__ == "__main__":
    unittest.main()
