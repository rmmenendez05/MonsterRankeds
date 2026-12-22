"""Dibuja el historial de cazas en PNG: una fila por caza con el icono del monstruo."""

from io import BytesIO

from PIL import Image, ImageDraw, ImageFilter

from models.hunt import Hunt, HuntReport, HuntTypes
from models.monster import ALWAYS_ARCHICURTIDO
from models.user import MonsterHunterGames
from services.card_drawing import BACKGROUND, MUTED, PANEL, TEXT, TRACK, draw_text, load_font
from services.display_names import GAME_NAMES, SHORT_GAME_NAMES, format_name
from services.monster_icon import render_monster_icon
from services.weapon_icon import render_weapon_icon

WIDTH = 1200
MARGIN = 48
HEADER = 190
ROW_HEIGHT = 120
ROW_GAP = 16
ICON = 88
WEAPON = 34
DETAILS_SIZE = 26
SEPARATOR = " · "
WIN = "#6cc070"
LOSS = "#e0705c"

# Aura alrededor del icono según la dificultad
CURTIDO_AURA = "#a65cff"
ARCHICURTIDO_AURA = "#ff5cc8"
AURA_COLORS = {HuntTypes.CURTIDO: CURTIDO_AURA, HuntTypes.ARCHICURTIDO: ARCHICURTIDO_AURA}
AURA_SIZE = 14  # cuánto sobresale del icono


def aura_color(report: HuntReport) -> str | None:
    """Color del aura, o None si no lleva.

    No la llevan los monstruos con la dificultad fija (Fatalis, Alatreon, Safi'jiiva…)
    ni los de Rise, que no tiene curtidos ni archicurtidos de verdad: sus afligidos,
    Apex y Risen solo cuentan como tales para los puntos.
    """
    if report.game is MonsterHunterGames.MH_RISE or report.monster in ALWAYS_ARCHICURTIDO:
        return None
    return AURA_COLORS.get(report.hunt_type)


def render_history_card(
    hunts: list[Hunt], total: int, game: MonsterHunterGames | None = None
) -> bytes:
    """`hunts` son las que se muestran, de la más reciente a la más antigua; `total`, todas."""
    height = HEADER + len(hunts) * (ROW_HEIGHT + ROW_GAP) + MARGIN - ROW_GAP
    image = Image.new("RGB", (WIDTH, height), BACKGROUND)
    draw = ImageDraw.Draw(image)

    count = f"{len(hunts)} de {total} cazas"
    draw_text(draw, (MARGIN, 62), "Tus últimas cazas", 30, MUTED)
    draw_text(draw, (WIDTH - MARGIN, 62), count, 30, MUTED, anchor="rm")
    title = GAME_NAMES[game] if game else "Todos los juegos"
    draw_text(draw, (MARGIN, 116), title, 52, TEXT, bold=True)

    y = HEADER
    for hunt in hunts:
        _draw_row(image, draw, y, hunt, show_game=game is None)
        y += ROW_HEIGHT + ROW_GAP

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _draw_row(
    image: Image.Image, draw: ImageDraw.ImageDraw, y: int, hunt: Hunt, show_game: bool
) -> None:
    report = hunt.report
    draw.rounded_rectangle((MARGIN, y, WIDTH - MARGIN, y + ROW_HEIGHT), 20, fill=PANEL)
    left = MARGIN + 20
    icon_y = y + (ROW_HEIGHT - ICON) // 2
    icon = render_monster_icon(report.game, report.monster, ICON)
    if icon:
        color = aura_color(report)
        if color:
            aura = _render_aura(icon, color)
            image.paste(aura, (left - AURA_SIZE, icon_y - AURA_SIZE), aura)
        image.paste(icon, (left, icon_y), icon)
    else:
        draw.rounded_rectangle((left, icon_y, left + ICON, icon_y + ICON), 16, fill=TRACK)

    text_x = left + ICON + 24
    points_x = WIDTH - MARGIN - 28
    name_width = points_x - 190 - text_x
    draw_text(
        draw, (text_x, y + 42), ", ".join(report.monsters), 36, TEXT, bold=True, max_width=name_width
    )
    details = hunt_details(hunt, show_game)
    if report.weapon:
        # El arma va la última, con su icono delante del nombre
        *details, weapon = details
        text = SEPARATOR.join(details) + SEPARATOR
        draw_text(draw, (text_x, y + 86), text, DETAILS_SIZE, MUTED)
        weapon_x = text_x + round(draw.textlength(text, font=load_font(DETAILS_SIZE, False)))
        icon = render_weapon_icon(report.weapon, WEAPON)
        image.paste(icon, (weapon_x, y + 86 - WEAPON // 2), icon)
        draw_text(draw, (weapon_x + WEAPON + 6, y + 86), weapon, DETAILS_SIZE, MUTED)
    else:
        draw_text(
            draw, (text_x, y + 86), SEPARATOR.join(details), DETAILS_SIZE, MUTED,
            max_width=name_width,
        )

    color = WIN if hunt.points > 0 else LOSS if hunt.points < 0 else MUTED
    draw_text(draw, (points_x, y + 42), f"{hunt.points:+d}", 40, color, bold=True, anchor="rm")
    result = "victoria" if report.won else "derrota"
    draw_text(draw, (points_x, y + 86), result, 26, MUTED, anchor="rm")


def hunt_details(hunt: Hunt, show_game: bool) -> list[str]:
    """Fecha, dificultad, juego (si se ven todos) y arma, si la caza la guardó."""
    report = hunt.report
    # La fecha va en UTC, que es como se guarda
    details = [hunt.created_at.strftime("%d/%m/%Y"), format_name(report.hunt_type).lower()]
    if show_game:
        details.append(SHORT_GAME_NAMES[report.game])
    if report.weapon:
        details.append(format_name(report.weapon).lower())
    return details


def _render_aura(icon: Image.Image, color: str) -> Image.Image:
    """Resplandor con la forma del icono, más grande y difuminado."""
    size = icon.width + AURA_SIZE * 2
    shape = Image.new("L", (size, size), 0)
    shape.paste(icon.getchannel("A"), (AURA_SIZE, AURA_SIZE))
    shape = shape.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6))
    aura = Image.new("RGBA", (size, size), color)
    aura.putalpha(shape)
    return aura
