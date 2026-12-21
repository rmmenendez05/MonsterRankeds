"""Colores y funciones de dibujo que comparten las tarjetas."""

from io import BytesIO

from PIL import Image, ImageDraw, ImageFont, ImageOps

from core.constants import FONTS_DIR
from models.user import MonsterHunterGames

BACKGROUND = "#15171c"
PANEL = "#20242c"
TRACK = "#363c48"
TEXT = "#f3f1ea"
MUTED = "#a3a9b5"

GAME_COLORS = {
    MonsterHunterGames.MH_WORLD: "#4fb3bf",
    MonsterHunterGames.MH_RISE: "#e0705c",
    MonsterHunterGames.MH_WILDS: "#e0a63a",
}


def draw_avatar(
    image: Image.Image,
    draw: ImageDraw.ImageDraw,
    position: tuple[int, int],
    size: int,
    username: str,
    avatar: bytes | None,
) -> None:
    """Avatar redondo o, si no hay imagen, un círculo con la inicial."""
    x, y = position
    if avatar is None:
        draw.ellipse((x, y, x + size, y + size), fill=TRACK)
        center = (x + size // 2, y + size // 2)
        draw_text(
            draw, center, username[:1].upper(), round(size * 0.47), TEXT, bold=True, anchor="mm"
        )
        return

    picture = ImageOps.fit(Image.open(BytesIO(avatar)).convert("RGBA"), (size, size))
    backdrop = Image.new("RGBA", picture.size, TRACK)
    backdrop.alpha_composite(picture)
    # Máscara grande y reducida después, para que el borde del círculo quede suave
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    image.paste(backdrop, position, mask.resize(picture.size))


def draw_text(
    draw: ImageDraw.ImageDraw,
    position: tuple[int, int],
    text: str,
    size: int,
    color: str,
    *,
    bold: bool = False,
    anchor: str = "lm",
    max_width: int | None = None,
    min_size: int = 28,
) -> None:
    """Escribe el texto; si no cabe, lo reduce y, como último recurso, lo recorta."""
    font = load_font(size, bold)
    if max_width is not None:
        while size > min_size and draw.textlength(text, font=font) > max_width:
            size -= 2
            font = load_font(size, bold)
        if draw.textlength(text, font=font) > max_width:
            while text and draw.textlength(text + "…", font=font) > max_width:
                text = text[:-1]
            text += "…"
    draw.text(position, text, font=font, fill=color, anchor=anchor)


def load_font(size: int, bold: bool) -> ImageFont.FreeTypeFont:
    # Segoe UI en Windows. En un servidor, la DejaVu incluida: la de Pillow no tiene tildes
    system, bundled = (
        ("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "DejaVuSans.ttf")
    )
    try:
        return ImageFont.truetype(system, size)
    except OSError:
        # Es más ancha que Segoe UI: algo más pequeña ocupa lo mismo
        return ImageFont.truetype(FONTS_DIR / bundled, round(size * 0.88))
