"""Descarga de la wiki de Fandom los iconos de los monstruos que aún no estén guardados.

Uso: python tools/download_monster_icons.py
Hay que volver a ejecutarlo cuando se añadan monstruos a src/models/monster.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from core.constants import MONSTER_ICONS_DIR
from models.monster import MONSTERS
from services.monster_wiki import download_icons


def main() -> None:
    missing = download_icons(MONSTER_ICONS_DIR, MONSTERS)
    total = sum(len(names) for names in MONSTERS.values())
    print(f"{total - len(missing)} de {total} iconos en {MONSTER_ICONS_DIR}")
    for game, monster in missing:
        print(f"  Sin icono: {monster} ({game})")
    if missing:
        sys.exit(1)


if __name__ == "__main__":
    main()
