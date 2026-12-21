"""Dibuja la estrella de cada subrango, al estilo de las de Monster Hunter."""

from functools import lru_cache
from math import cos, pi, sin

from PIL import Image, ImageDraw

from models.user import SubRanks

# Degradado de cada estrella: color de arriba y color de abajo
STAR_COLORS = {
    SubRanks.RANGO_BAJO: ("#35d6f5", "#1c86ff"),
    SubRanks.RANGO_ALTO: ("#ff8a1f", "#f4511e"),
    SubRanks.RANGO_MAESTRO: ("#fff36b", "#f5c400"),
}
OUTLINE = "#0b0d11"
MEDAL = "#4a3a05"

# Se dibuja más grande y se reduce después, para que los bordes queden suaves
SCALE = 4


@lru_cache
def render_rank_star(subrank: SubRanks, size: int) -> Image.Image:
    """Devuelve la estrella con fondo transparente."""
    big = size * SCALE
    center = big / 2
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    shape = Image.new("L", (big, big), 0)  # zona que se rellena con el degradado
    shape_draw = ImageDraw.Draw(shape)

    if subrank is SubRanks.RANGO_MAESTRO:
        # La de maestro va dentro de un aro
        draw.circle((center, center), big * 0.49, fill=OUTLINE)
        draw.circle((center, center), big * 0.40, fill=MEDAL)
        shape_draw.circle((center, center), big * 0.46, outline=255, width=round(big * 0.08))
        shape_draw.polygon(_star_points(center, center, big * 0.41), fill=255)
    else:
        middle = big * 0.53  # una estrella ocupa más por arriba que por abajo
        points = _star_points(center, middle, big * 0.44)
        border = big * 0.05
        draw.polygon(points, fill=OUTLINE)
        draw.line([*points, points[0]], fill=OUTLINE, width=round(border * 2))
        for point in points:
            draw.circle(point, border, fill=OUTLINE)
        shape_draw.polygon(points, fill=255)

    top, bottom = STAR_COLORS[subrank]
    gradient = Image.composite(
        Image.new("RGBA", image.size, bottom),
        Image.new("RGBA", image.size, top),
        Image.linear_gradient("L").resize(image.size),
    )
    image.paste(gradient, (0, 0), shape)
    return image.resize((size, size), Image.Resampling.LANCZOS)


def _star_points(x: float, y: float, radius: float) -> list[tuple[float, float]]:
    points = []
    for index in range(10):
        distance = radius if index % 2 == 0 else radius * 0.46
        angle = index * pi / 5 - pi / 2
        points.append((x + distance * cos(angle), y + distance * sin(angle)))
    return points
