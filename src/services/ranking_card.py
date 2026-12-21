"""Dibuja la clasificación en PNG: podio con los tres primeros y una fila por cada uno de los demás."""

from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageDraw

from models.character import Character
from services.card_drawing import BACKGROUND, MUTED, PANEL, TEXT, draw_avatar, draw_text, load_font
from services.display_names import format_name, rank_name
from services.rank_icon import render_rank_icon
from services.rank_star import render_rank_star

WIDTH = 1200
MARGIN = 48
STAR = 40

PODIUM_BOTTOM = 850
COLUMN_WIDTH = 352
COLUMN_GAP = 24


@dataclass(frozen=True)
class PodiumPlace:
    column: int  # 0 izquierda, 1 centro, 2 derecha
    top: int
    avatar: int
    icon: int
    color: str


PODIUM = {
    1: PodiumPlace(column=1, top=258, avatar=168, icon=236, color="#f2c230"),
    2: PodiumPlace(column=0, top=318, avatar=140, icon=190, color="#c3cad6"),
    3: PodiumPlace(column=2, top=358, avatar=128, icon=160, color="#d08a4e"),
}

ROW_HEIGHT = 112
ROW_GAP = 16


@dataclass(frozen=True)
class RankingRow:
    position: int
    username: str
    character: Character
    points: str
    detail: str = ""  # desglose por juego, solo en la clasificación global


def render_ranking_card(
    title: str, rows: list[RankingRow], players: int, avatars: dict[int, bytes | None]
) -> bytes:
    """`avatars` va por posición. Las filas pueden saltar puestos: se marca con puntos suspensivos."""
    others = [row for row in rows if row.position not in PODIUM]
    height = PODIUM_BOTTOM + MARGIN + len(others) * (ROW_HEIGHT + ROW_GAP)
    has_gap = any(row.position != index for index, row in enumerate(rows, start=1))
    if has_gap:
        height += ROW_GAP * 3
    image = Image.new("RGB", (WIDTH, height), BACKGROUND)
    draw = ImageDraw.Draw(image)

    count = f"{players} jugador" if players == 1 else f"{players} jugadores"
    draw_text(draw, (MARGIN, 62), "Ranking", 30, MUTED)
    draw_text(draw, (WIDTH - MARGIN, 62), count, 30, MUTED, anchor="rm")
    draw_text(draw, (MARGIN, 116), title, 52, TEXT, bold=True)

    for row in rows:
        if row.position in PODIUM:
            _draw_podium_place(image, draw, row, avatars.get(row.position))

    y = PODIUM_BOTTOM + ROW_GAP * 2
    previous = len(PODIUM)
    for row in others:
        if row.position != previous + 1:
            draw_text(draw, (WIDTH // 2, y + ROW_GAP), "…", 40, MUTED, anchor="mm")
            y += ROW_GAP * 3
        _draw_row(image, draw, y, row, avatars.get(row.position))
        y += ROW_HEIGHT + ROW_GAP
        previous = row.position

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _draw_podium_place(
    image: Image.Image, draw: ImageDraw.ImageDraw, row: RankingRow, avatar: bytes | None
) -> None:
    place = PODIUM[row.position]
    left = MARGIN + place.column * (COLUMN_WIDTH + COLUMN_GAP)
    center = left + COLUMN_WIDTH // 2
    text_width = COLUMN_WIDTH - 40
    draw.rounded_rectangle((left, place.top, left + COLUMN_WIDTH, PODIUM_BOTTOM), 24, fill=PANEL)

    # El avatar asoma por encima de la columna, con un aro del color de la medalla
    avatar_y = place.top - place.avatar // 2
    draw.circle((center, place.top), place.avatar // 2 + 8, fill=place.color)
    draw_avatar(
        image, draw, (center - place.avatar // 2, avatar_y), place.avatar, row.username, avatar
    )
    badge_y = place.top + place.avatar // 2 + 4
    draw.circle((center, badge_y), 28, fill=place.color, outline=PANEL, width=5)
    draw_text(draw, (center, badge_y), str(row.position), 34, BACKGROUND, bold=True, anchor="mm")

    y = badge_y + 60
    draw_text(
        draw, (center, y), row.username, 38, TEXT, bold=True, anchor="mm", max_width=text_width
    )
    # Los textos se colocan desde abajo; el icono ocupa el hueco que queda
    bottom = PODIUM_BOTTOM - (72 if row.detail else 38)
    icon = render_rank_icon(row.character.rank, place.icon, PANEL)
    icon_y = (y + 24 + bottom - 116 - place.icon) // 2
    image.paste(icon, (center - place.icon // 2, icon_y))
    draw_text(
        draw,
        (center, bottom - 92),
        rank_name(row.character.rank),
        34,
        TEXT,
        bold=True,
        anchor="mm",
        max_width=text_width,
    )
    subrank = format_name(row.character.subrank)
    subrank_width = STAR + 10 + _text_width(draw, subrank, 28)
    _draw_subrank(image, draw, (center - subrank_width // 2, bottom - 46), row.character)
    draw_text(draw, (center, bottom), row.points, 28, place.color, bold=True, anchor="mm")
    if row.detail:
        draw_text(
            draw,
            (center, bottom + 36),
            row.detail,
            24,
            MUTED,
            anchor="mm",
            max_width=COLUMN_WIDTH - 24,
            min_size=18,
        )


def _draw_row(
    image: Image.Image, draw: ImageDraw.ImageDraw, y: int, row: RankingRow, avatar: bytes | None
) -> None:
    right = WIDTH - MARGIN - 32
    middle = y + ROW_HEIGHT // 2
    icon = ROW_HEIGHT - 8
    draw.rounded_rectangle((MARGIN, y, WIDTH - MARGIN, y + ROW_HEIGHT), 20, fill=PANEL)
    draw_text(
        draw, (MARGIN + 48, middle), str(row.position), 36, MUTED, bold=True, anchor="mm", max_width=80
    )
    draw_avatar(image, draw, (MARGIN + 96, middle - 38), 76, row.username, avatar)
    name_x, icon_x = MARGIN + 196, 570
    name_y = middle - 18 if row.detail else middle
    name_width = icon_x - name_x - 12
    draw_text(draw, (name_x, name_y), row.username, 34, TEXT, bold=True, max_width=name_width)
    if row.detail:
        draw_text(draw, (name_x, middle + 24), row.detail, 24, MUTED, max_width=name_width, min_size=18)

    image.paste(render_rank_icon(row.character.rank, icon, PANEL), (icon_x, y + 4))
    rank_x = icon_x + icon + 16
    draw_text(
        draw,
        (rank_x, middle - 22),
        rank_name(row.character.rank),
        34,
        TEXT,
        bold=True,
        max_width=right - rank_x,
    )
    _draw_subrank(image, draw, (rank_x, middle + 24), row.character)
    # «pts» para que quepa junto a «Rango maestro»
    points = row.points.replace("puntos", "pts")
    draw_text(draw, (right, middle + 24), points, 26, MUTED, anchor="rm")


def _draw_subrank(
    image: Image.Image,
    draw: ImageDraw.ImageDraw,
    position: tuple[int, int],
    character: Character,
) -> None:
    x, y = position
    star = render_rank_star(character.subrank, STAR)
    image.paste(star, (x, y - STAR // 2), star)
    draw_text(draw, (x + STAR + 10, y), format_name(character.subrank), 28, MUTED)


def _text_width(draw: ImageDraw.ImageDraw, text: str, size: int) -> int:
    return round(draw.textlength(text, font=load_font(size, bold=False)))
