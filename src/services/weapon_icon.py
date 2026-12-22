"""Carga el icono de cada arma, sin fondo, para la tarjeta."""

from functools import lru_cache

from PIL import Image

from core.constants import WEAPON_ICONS_DIR
from models.hunt import Weapons
from services.card_drawing import load_icon

WEAPON_ICON_FILES = {
    Weapons.GRAN_ESPADA: "great-sword.png",
    Weapons.ESPADA_LARGA: "long-sword.png",
    Weapons.ESPADA_Y_ESCUDO: "sns.png",
    Weapons.ESPADAS_DOBLES: "duales.png",
    Weapons.MARTILLO: "hammer.png",
    Weapons.CORNAMUSA: "corn.png",
    Weapons.LANZA: "lance.png",
    Weapons.LANZA_PISTOLA: "gunlance.png",
    Weapons.HACHA_ESPADA: "switch-axe.png",
    Weapons.HACHA_CARGADA: "charge-blade.png",
    Weapons.GLAIVE_INSECTO: "glaive.png",
    Weapons.BALLESTA_LIGERA: "light-ballesta.png",
    Weapons.BALLESTA_PESADA: "heavy-ballesta.png",
    Weapons.ARCO: "bow.png",
}

@lru_cache
def render_weapon_icon(weapon: Weapons, size: int) -> Image.Image:
    """Icono cuadrado y con fondo transparente, aunque el PNG traiga uno blanco."""
    icon = load_icon(WEAPON_ICONS_DIR / WEAPON_ICON_FILES[weapon])
    return icon.resize((size, size), Image.LANCZOS)
