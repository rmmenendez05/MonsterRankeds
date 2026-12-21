"""Análisis de equilibrio del sistema de rangos, con las mismas reglas que usa el bot.

Uso: python tools/balance.py > docs/equilibrio.md
"""

import math
import random
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from models.hunt import HuntReport, HuntTypes
from models.user import MonsterHunterGames, Ranks, SubRanks
from services.display_names import format_name, rank_name
from services.ranking import (
    POINTS_PER_SUBRANK,
    apply_points,
    calculate_score,
    counts_for_rank,
    get_multiplier,
    is_last_step,
    points_per_minute,
)

NORMAL, CURTIDO, ARCHICURTIDO = HuntTypes
BAJO, ALTO, MAESTRO = SubRanks
# Duraciones orientativas del reglamento
MINUTES = {NORMAL: 5, CURTIDO: 10, ARCHICURTIDO: 25}
RUNS = 300
MAX_HUNTS = 5000


@dataclass(frozen=True)
class Profile:
    """Hipótesis sobre un jugador: no salen de datos reales."""

    name: str
    quest_rank: SubRanks
    mix: dict[HuntTypes, float]  # reparto de dificultades
    solo: float  # parte de las cazas en solitario
    win: float  # probabilidad de victoria
    win_death: float  # probabilidad de un desmayo en una victoria


PROFILES = [
    Profile("Principiante", BAJO, {NORMAL: 0.8, CURTIDO: 0.2}, 0, 0.65, 0.4),
    Profile("Experimentado", ALTO, {NORMAL: 0.3, CURTIDO: 0.6, ARCHICURTIDO: 0.1}, 0, 0.85, 0.2),
    Profile("Experto", MAESTRO, {CURTIDO: 0.6, ARCHICURTIDO: 0.4}, 0.5, 0.95, 0.05),
    Profile("Solo archicurtidos", ALTO, {ARCHICURTIDO: 1}, 0, 0.7, 0.3),
    Profile("Siempre en solitario", ALTO, {CURTIDO: 1}, 1, 0.8, 0.2),
    Profile("Siempre en grupo", ALTO, {CURTIDO: 1}, 0, 0.8, 0.2),
]


def make_report(hunt_type=NORMAL, quest_rank=ALTO, solo=False, nine=False, multiple=False,
                won=True, deaths=0) -> HuntReport:
    return HuntReport(
        game=MonsterHunterGames.MH_WORLD, monster="", hunt_type=hunt_type, quest_rank=quest_rank,
        won=won, deaths=deaths, players=1 if solo else 4,
        duration_seconds=MINUTES[hunt_type] * 60, nine_stars=nine, multiple_targets=multiple,
    )


def score(**values) -> int:
    return calculate_score(make_report(**values)).total


def number(value: float, decimals: int = 1) -> str:
    return f"{value:.{decimals}f}".replace(".", ",")


def table(headers: list[str], rows: list[list]) -> None:
    print("|" + "|".join(headers) + "|")
    print("|---" + "|---:" * (len(headers) - 1) + "|")
    for row in rows:
        print("|" + "|".join(str(cell) for cell in row) + "|")
    print()


def print_difficulties() -> None:
    print("## Rentabilidad de cada dificultad\n")
    print("Victorias sin desmayos, en rango alto y con la misma duración en solitario y en grupo.\n")
    rows = []
    for hunt_type in HuntTypes:
        group, solo = score(hunt_type=hunt_type), score(hunt_type=hunt_type, solo=True)
        seconds = MINUTES[hunt_type] * 60
        rows.append([
            format_name(hunt_type), MINUTES[hunt_type], group,
            number(points_per_minute(group, seconds)), solo,
            number(points_per_minute(solo, seconds)),
        ])
    table(["Dificultad", "Minutos", "Grupo", "Grupo/min", "Solitario", "Solitario/min"], rows)


def print_progression() -> None:
    print("## Misiones y horas para llegar a cada rango\n")
    print("En grupo, ganando siempre y sin desmayos, con misiones de rango alto (de rango maestro en "
          "los rangos que lo exigen). Al subir de subrango se pierden "
          "los puntos sobrantes, así que cada uno se cuenta por separado.\n")
    rows, needed = [], 0
    hunts = dict.fromkeys(HuntTypes, 0)
    goals = [
        (rank_name(rank), POINTS_PER_SUBRANK[rank], ALTO if counts_for_rank(rank, ALTO) else MAESTRO)
        for rank in Ranks
    ]
    for name, cost, quest_rank in [*goals, ("Progresión completa", 0, ALTO)]:
        cells = [name, needed]
        for hunt_type in HuntTypes:
            cells.append(f"{hunts[hunt_type]} ({number(hunts[hunt_type] * MINUTES[hunt_type] / 60)} h)")
            hunts[hunt_type] += len(SubRanks) * math.ceil(
                cost / score(hunt_type=hunt_type, quest_rank=quest_rank)
            )
        rows.append(cells)
        needed += cost * len(SubRanks)
    table(["Rango", "Puntos", "Normal", "Curtido", "Archicurtido"], rows)


def print_break_even() -> None:
    print("## Porcentaje de victorias para no perder puntos\n")
    print("Sin desmayos en las victorias. En la derrota se supone un desmayo en grupo y tres en solitario.\n")
    rows = []
    for hunt_type in HuntTypes:
        cells = [format_name(hunt_type)]
        for solo in (False, True):
            gain = score(hunt_type=hunt_type, solo=solo)
            loss = -score(hunt_type=hunt_type, solo=solo, won=False, deaths=3 if solo else 1)
            cells.append(f"{loss / (gain + loss):.0%}")
        rows.append(cells)
    table(["Dificultad", "Grupo", "Solitario"], rows)


def print_best_combinations() -> None:
    print("## Combinaciones más rentables\n")
    print("Puntos por minuto con las duraciones orientativas. Una misión con varios objetivos o en "
          "solitario suele durar más, y eso no está incluido.\n")
    combinations = []
    flags = (False, True)
    for hunt_type in HuntTypes:
        for rank in SubRanks:
            if hunt_type is ARCHICURTIDO and rank is BAJO:
                continue  # no existen
            for solo in flags:
                for nine in flags if hunt_type is CURTIDO else (False,):
                    for multiple in flags:
                        values = dict(hunt_type=hunt_type, quest_rank=rank, solo=solo, nine=nine,
                                      multiple=multiple)
                        extras = [text for text, on in (("solitario", solo), ("9 estrellas", nine),
                                                        ("varios objetivos", multiple)) if on]
                        points = score(**values)
                        combinations.append([
                            ", ".join([format_name(hunt_type), format_name(rank).lower(), *extras]),
                            "×" + number(get_multiplier(make_report(**values)) / 100, 2), points,
                            points_per_minute(points, MINUTES[hunt_type] * 60),
                        ])
    combinations.sort(key=lambda row: -row[3])
    table(["Combinación", "Multiplicador", "Puntos", "Puntos/min"],
          [[*row[:3], number(row[3])] for row in combinations[:8]])


def simulate(profile: Profile, rng: random.Random) -> tuple[int, float] | None:
    """Cazas y horas hasta completar la progresión, o None si no lo consigue."""
    state = (Ranks.PAPEL_CON_DIARREA, BAJO, 0)
    minutes = 0
    types, weights = list(profile.mix), list(profile.mix.values())
    for hunts in range(1, MAX_HUNTS + 1):
        hunt_type = rng.choices(types, weights)[0]
        solo = rng.random() < profile.solo
        won = rng.random() < profile.win
        deaths = int(rng.random() < profile.win_death) if won else 3 if solo else 1
        quest_rank = profile.quest_rank
        if not counts_for_rank(state[0], quest_rank):
            quest_rank = MAESTRO
        points = score(hunt_type=hunt_type, quest_rank=quest_rank, solo=solo, won=won,
                       deaths=deaths)
        state = apply_points(*state, points)
        minutes += MINUTES[hunt_type]
        if is_last_step(*state[:2]) and state[2] >= POINTS_PER_SUBRANK[state[0]]:
            return hunts, minutes / 60
    return None


def print_profiles() -> None:
    print("## Simulación de perfiles\n")
    print(f"**Todo lo de la primera tabla son hipótesis**, no datos reales. Cada perfil se simula "
          f"{RUNS} veces, con un máximo de {MAX_HUNTS} cazas. En una derrota se supone un desmayo "
          "en grupo y tres en solitario. No se aplican 9 estrellas ni varios objetivos. "
          "En los rangos que lo exigen, todos pasan a misiones de rango maestro.\n")
    table(["Perfil", "Rango de misión", "Dificultades", "Solitario", "Victorias", "Victorias con desmayo"], [
        [p.name, format_name(p.quest_rank),
         ", ".join(f"{format_name(t).lower()} {w:.0%}" for t, w in p.mix.items()),
         f"{p.solo:.0%}", f"{p.win:.0%}", f"{p.win_death:.0%}"] for p in PROFILES
    ])
    rows = []
    for profile in PROFILES:
        rng = random.Random(1)
        results = [r for r in (simulate(profile, rng) for _ in range(RUNS)) if r]
        completed = f"{len(results) / RUNS:.0%}"
        if results:
            hunts, hours = (statistics.median(values) for values in zip(*results))
            rows.append([profile.name, completed, round(hunts), f"{number(hours)} h"])
        else:
            rows.append([profile.name, completed, "-", "-"])
    table(["Perfil", "Completa los 15.600 puntos", "Cazas (mediana)", "Tiempo (mediana)"], rows)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    print("# Equilibrio del sistema de rangos\n")
    print("Generado con `python tools/balance.py`. Si cambian las reglas, hay que volver a generarlo.\n")
    print_difficulties()
    print_progression()
    print_break_even()
    print_best_combinations()
    print_profiles()


if __name__ == "__main__":
    main()
