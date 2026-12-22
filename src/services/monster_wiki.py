"""Descarga los iconos de los monstruos de la wiki de Fandom.

Solo lo usa tools/download_monster_icons.py: el bot lee los iconos ya guardados.
monsterhunterwiki.org no deja usar su API a los bots (la protege Cloudflare), así que se
usa la de monsterhunter.fandom.com. Las descargas se hacen con curl: el servidor de imágenes
de Fandom rechaza las peticiones de Python, aunque se identifiquen igual.
"""

import json
import logging
import subprocess
from collections.abc import Callable, Iterable, Mapping
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode

from PIL import Image, UnidentifiedImageError

from models.user import MonsterHunterGames
from services.monster_icon import icon_file_name

API_URL = "https://monsterhunter.fandom.com/api.php"
USER_AGENT = "MonsterRankedsBot/1.0"
TIMEOUT_SECONDS = 20
DOWNLOAD_WIDTH = 128  # la wiki entrega una miniatura de este ancho
# Prefijo de los archivos de cada juego. Primero la expansión, que incluye a todos
WIKI_PREFIXES = {
    MonsterHunterGames.MH_WORLD: ("MHWI", "MHW"),
    MonsterHunterGames.MH_RISE: ("MHRS", "MHRise"),
    MonsterHunterGames.MH_WILDS: ("MHWilds",),
}

log = logging.getLogger(__name__)

Fetch = Callable[[MonsterHunterGames, str], bytes | None]


def wiki_file_titles(game: MonsterHunterGames, monster: str) -> list[str]:
    return [f"File:{prefix}-{monster} Icon.png" for prefix in WIKI_PREFIXES[game]]


def _open_url(url: str) -> bytes:
    """Descarga con curl. Si falla, lanza OSError como cualquier error de red."""
    command = ["curl", "--fail", "--silent", "--show-error", "--location",
               "--user-agent", USER_AGENT, "--max-time", str(TIMEOUT_SECONDS), url]
    try:
        return subprocess.run(command, capture_output=True, check=True).stdout
    except subprocess.CalledProcessError as error:
        raise OSError(error.stderr.decode(errors="replace").strip()) from error


def fetch_from_wiki(
    game: MonsterHunterGames, monster: str, open_url: Callable[[str], bytes] = _open_url
) -> bytes | None:
    """Descarga el icono del monstruo, o None si la wiki no lo tiene o no responde."""
    titles = wiki_file_titles(game, monster)
    query = urlencode({
        "action": "query",
        "titles": "|".join(titles),
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": DOWNLOAD_WIDTH,
        "format": "json",
        "formatversion": 2,
    })
    try:
        pages = json.loads(open_url(f"{API_URL}?{query}"))["query"]["pages"]
        found = {page["title"]: page["imageinfo"][0] for page in pages if page.get("imageinfo")}
        for title in titles:
            if title in found:
                return open_url(found[title].get("thumburl") or found[title]["url"])
    except (OSError, ValueError, KeyError, IndexError) as error:
        log.warning("No se pudo descargar el icono de %s (%s): %s", monster, game, error)
    return None


def download_icons(
    folder: Path,
    monsters: Mapping[MonsterHunterGames, Iterable[str]],
    fetch: Fetch = fetch_from_wiki,
) -> list[tuple[MonsterHunterGames, str]]:
    """Guarda en `folder` los iconos que falten. Devuelve los que no se pudieron descargar."""
    missing = []
    for game, names in monsters.items():
        for monster in names:
            path = folder / game.value / icon_file_name(monster)
            if path.is_file():
                continue
            image = _decode(fetch(game, monster))
            if image is None:
                missing.append((game, monster))
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            image.save(path, "PNG")
    return missing


def _decode(data: bytes | None) -> Image.Image | None:
    if not data:
        return None
    try:
        with Image.open(BytesIO(data)) as image:
            return image.convert("RGBA")
    except (UnidentifiedImageError, OSError):
        return None
