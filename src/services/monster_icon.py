"""Iconos de los monstruos para las tarjetas, guardados en src/icons/monster."""

import re
from functools import lru_cache
from pathlib import Path

from PIL import Image

from core.constants import MONSTER_ICONS_DIR
from models.user import MonsterHunterGames


def icon_file_name(monster: str) -> str:
    """«Safi'jiiva» se guarda como Safi_jiiva.png."""
    return re.sub(r"[^A-Za-z0-9]+", "_", monster).strip("_") + ".png"


def monster_icon_path(game: MonsterHunterGames, monster: str) -> Path:
    return MONSTER_ICONS_DIR / MonsterHunterGames(game).value / icon_file_name(monster)


@lru_cache
def render_monster_icon(game: MonsterHunterGames, monster: str, size: int) -> Image.Image | None:
    """Icono cuadrado con fondo transparente, o None si ese monstruo no tiene."""
    path = monster_icon_path(game, monster)
    if not path.is_file():
        return None
    with Image.open(path) as source:
        icon = source.convert("RGBA")
    side = max(icon.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(icon, ((side - icon.width) // 2, (side - icon.height) // 2))
    return square.resize((size, size), Image.LANCZOS)
