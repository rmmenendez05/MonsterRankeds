"""Carga el icono de cada rango y lo adapta a la tarjeta."""

from functools import lru_cache

from PIL import Image, ImageChops

from core.constants import RANK_ICONS_DIR
from models.user import Ranks

ICON_FILES = {
    Ranks.PAPEL_CON_DIARREA: "papel_diarrea.png",
    Ranks.BOLA_DE_LEFA: "bola_lefa.png",
    Ranks.NIGGERGIGANTE: "niggergigante.png",
    Ranks.MACHALITA: "machalita.png",
    Ranks.BUFAS_DE_MITSUHA: "bufas_mitsuha.png",
    Ranks.LA_PRUEBA_DEL_VIRGEN: "prueba_virgen.png",
    Ranks.FA_DE_RAJANG: "fah_rajang.png",
    Ranks.EL_SI_DE_FATALIS: "el_si_fatalis.png",
}

# Margen vacío que se recorta por cada lado, en proporción al tamaño
CROP = 0.07


@lru_cache
def render_rank_icon(rank: Ranks, size: int, background: str) -> Image.Image:
    """Devuelve el icono con su fondo oscuro fundido con el color indicado."""
    with Image.open(RANK_ICONS_DIR / ICON_FILES[rank]) as source:
        icon = source.convert("RGB")
    width, height = icon.size
    box = (width * CROP, height * CROP, width * (1 - CROP), height * (1 - CROP))
    icon = icon.resize((size, size), Image.Resampling.LANCZOS, box=box)

    # Lo más oscuro que el panel toma su color, y el resplandor se apaga hacia los bordes
    panel = Image.new("RGB", icon.size, background)
    blended = ImageChops.lighter(icon, panel)
    distance = Image.radial_gradient("L").resize(icon.size)  # 0 en el centro, 255 en las esquinas
    fade = distance.point(lambda value: max(0, min(255, (205 - value) * 6)))
    return Image.composite(blended, panel, fade)
