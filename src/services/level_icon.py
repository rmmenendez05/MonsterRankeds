"""Iconos del RC y el RM para la tarjeta de perfil."""

from functools import lru_cache

from PIL import Image

from core.constants import LEVEL_ICONS_DIR
from services.card_drawing import load_icon

# hr.png es el del rango de cazador (RC) y mr.png, el del rango maestro (RM)
LEVEL_ICON_FILES = {"RC": "hr.png", "RM": "mr.png"}


@lru_cache
def render_level_icon(level: str, size: int) -> Image.Image:
    """Icono cuadrado con fondo transparente. hr.png trae uno blanco y se quita aquí."""
    icon = load_icon(LEVEL_ICONS_DIR / LEVEL_ICON_FILES[level])
    return icon.resize((size, size), Image.LANCZOS)
