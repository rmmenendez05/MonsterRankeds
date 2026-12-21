"""Dibuja el perfil de un cazador como una tarjeta en PNG."""

from io import BytesIO

from PIL import Image, ImageDraw

from models.character import Character
from models.user import Ranks, SubRanks, User
from services.activity import get_rc, get_rm
from services.card_drawing import (
    BACKGROUND,
    GAME_COLORS,
    MUTED,
    PANEL,
    TEXT,
    TRACK,
    draw_avatar,
    draw_text,
)
from services.display_names import GAME_NAMES, format_name, points_text, rank_name
from services.rank_icon import render_rank_icon
from services.rank_star import render_rank_star
from services.ranking import POINTS_PER_SUBRANK

# La tarjeta se dibuja al doble de tamaño para que el texto se vea nítido en Discord
WIDTH = 1200
MARGIN = 48
AVATAR = 144
HEADER = 240
PANEL_HEIGHT = 306
GAP = 28
ICON = 224
STAR = 48


def render_profile_card(
    user: User, characters: list[Character], avatar: bytes | None = None
) -> bytes:
    rows = max(len(characters), 1)
    height = HEADER + rows * PANEL_HEIGHT + (rows - 1) * GAP + MARGIN
    image = Image.new("RGB", (WIDTH, height), BACKGROUND)
    draw = ImageDraw.Draw(image)

    draw_avatar(image, draw, (MARGIN, MARGIN), AVATAR, user.username, avatar)
    text_x = MARGIN + AVATAR + 36
    draw_text(draw, (text_x, 82), "MonsterRankeds", 30, MUTED)
    levels_x = WIDTH - MARGIN - 250
    draw_text(
        draw, (text_x, 142), user.username, 60, TEXT, bold=True, max_width=levels_x - text_x - 24
    )
    levels = (("RC", get_rc(user.activity)), ("RM", get_rm(user.activity)))
    for index, (label, level) in enumerate(levels):
        center = levels_x + 62 + index * 126
        draw_text(draw, (center, 82), label, 30, MUTED, anchor="mm")
        draw_text(draw, (center, 142), str(level), 60, TEXT, bold=True, anchor="mm", max_width=112)

    y = HEADER
    for character in characters:
        _draw_character(image, draw, y, character)
        y += PANEL_HEIGHT + GAP
    if not characters:
        draw.rounded_rectangle((MARGIN, y, WIDTH - MARGIN, y + PANEL_HEIGHT), 24, fill=PANEL)
        draw_text(draw, (WIDTH // 2, y + 108), "Sin personajes vinculados", 42, TEXT, bold=True, anchor="mm")
        draw_text(draw, (WIDTH // 2, y + 166), "Usa /link para vincular uno", 32, MUTED, anchor="mm")

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _draw_character(
    image: Image.Image, draw: ImageDraw.ImageDraw, y: int, character: Character
) -> None:
    color = GAME_COLORS[character.game]
    left, right = MARGIN + 36, WIDTH - MARGIN - 36
    icon_x = 490
    middle = icon_x + ICON + 20
    draw.rounded_rectangle((MARGIN, y, WIDTH - MARGIN, y + PANEL_HEIGHT), 24, fill=PANEL)

    draw_text(draw, (left, y + 62), GAME_NAMES[character.game], 30, color, bold=True)
    draw_text(
        draw, (left, y + 122), character.name, 46, TEXT, bold=True, max_width=icon_x - left - 16
    )
    draw_text(draw, (left, y + 182), points_text(character), 30, MUTED)

    image.paste(render_rank_icon(character.rank, ICON, PANEL), (icon_x, y + 14))

    draw_text(draw, (middle, y + 62), "Rango", 30, MUTED)
    draw_text(
        draw, (middle, y + 122), rank_name(character.rank), 46, TEXT, bold=True, max_width=right - middle
    )
    star = render_rank_star(character.subrank, STAR)
    image.paste(star, (middle, y + 182 - STAR // 2), star)
    draw_text(draw, (middle + STAR + 12, y + 182), format_name(character.subrank), 30, MUTED)

    # Un tramo por rango: llenos los superados y, el actual, según los puntos que lleva
    ranks = list(Ranks)
    current = ranks.index(character.rank)
    step = (right - left + 10) / len(ranks)
    for index in range(len(ranks)):
        x = left + index * step
        draw.rounded_rectangle((x, y + 252, x + step - 10, y + 266), 7, fill=TRACK)
        filled = 1 if index < current else _rank_progress(character) if index == current else 0
        if filled:
            width = max(filled * (step - 10), 14)
            draw.rounded_rectangle((x, y + 252, x + width, y + 266), 7, fill=color)


def _rank_progress(character: Character) -> float:
    """Parte del rango completada, de 0 a 1, contando sus tres subrangos."""
    subranks = list(SubRanks)
    current = min(character.rank_exp / POINTS_PER_SUBRANK[character.rank], 1)
    return (subranks.index(character.subrank) + current) / len(subranks)
