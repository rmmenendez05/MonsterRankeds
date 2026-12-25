"""Reglas de puntos y rangos, sin base de datos ni Discord."""

from dataclasses import dataclass

from models.hunt import HuntReport, HuntTypes
from models.user import MonsterHunterGames, Ranks, SubRanks

# Puntos para superar cada subrango de un rango
POINTS_PER_SUBRANK = {
    Ranks.PAPEL_CON_DIARREA: 200,
    Ranks.BOLA_DE_LEFA: 300,
    Ranks.NIGGERGIGANTE: 400,
    Ranks.MACHALITA: 500,
    Ranks.BUFAS_DE_MITSUHA: 700,
    Ranks.LA_PRUEBA_DEL_VIRGEN: 800,
    Ranks.FA_DE_RAJANG: 1000,
    Ranks.EL_SI_DE_FATALIS: 1300,
}

# En estos rangos solo se ganan o pierden puntos con misiones de rango maestro
MASTER_RANK_ONLY = {Ranks.FA_DE_RAJANG, Ranks.EL_SI_DE_FATALIS}
LAST_RANK = Ranks.EL_SI_DE_FATALIS
# Juegos con un tope más bajo. Wilds no tiene rango maestro hasta la expansión Ascendance
TOP_RANKS = {MonsterHunterGames.MH_WILDS: Ranks.LA_PRUEBA_DEL_VIRGEN}

BASE_POINTS = {
    HuntTypes.NORMAL: 40,
    HuntTypes.CURTIDO: 80,
    HuntTypes.ARCHICURTIDO: 250,
}

# Bonificaciones en centésimas (50 = 0,5), para que las cuentas sean exactas.
# Total = base + base × bonificaciones. No se encadenan: se suman entre sí, siempre
# sobre la base (0,5 + 1 = 1,5). El rango alto no tiene.
BASE_MULTIPLIER = 100  # la base, que siempre cuenta una vez
MASTER_RANK_BONUS = 50
SOLO_BONUS = 100
MULTIPLE_TARGETS_BONUS = 30  # la misma con 2 que con 4 monstruos
# Además, lo ganado se multiplica por el número de monstruos
# El rango bajo no se suma: divide entre dos el multiplicador total (×0,5)
LOW_RANK_DIVISOR = 2

# Penalizaciones por jugador. No llevan multiplicador.
DEATH_PENALTY = 60
DEFEAT_PENALTY = 100
MAX_PENALTY = 180


@dataclass(frozen=True)
class Score:
    base: int
    multiplier: int  # en centésimas
    earned: int
    lost: int

    @property
    def total(self) -> int:
        return self.earned - self.lost


def calculate_score(report: HuntReport) -> Score:
    """Puntos de una partida: (base + base × bonificaciones) × monstruos - penalizaciones.

    Las penalizaciones son por jugador: no se multiplican por los monstruos.
    """
    base = BASE_POINTS[report.hunt_type]
    multiplier = get_multiplier(report)
    # La división es exacta con los valores actuales; hay un test que lo comprueba
    earned = base * multiplier // 100 * report.monsters if report.won else 0
    lost = report.deaths * DEATH_PENALTY + (0 if report.won else DEFEAT_PENALTY)
    return Score(base, multiplier, earned, min(lost, MAX_PENALTY))


def counts_for_rank(rank: Ranks, quest_rank: SubRanks) -> bool:
    """Si una misión de ese rango puede cambiar los puntos de quien está en `rank`."""
    return rank not in MASTER_RANK_ONLY or quest_rank is SubRanks.RANGO_MAESTRO


def get_bonus(report: HuntReport) -> int:
    """Suma de las bonificaciones en centésimas, sin la base ni el recorte del rango bajo."""
    bonus = 0
    if report.quest_rank is SubRanks.RANGO_MAESTRO:
        bonus += MASTER_RANK_BONUS
    if report.solo:
        bonus += SOLO_BONUS
    if report.multiple_targets:
        bonus += MULTIPLE_TARGETS_BONUS
    return bonus


def get_multiplier(report: HuntReport) -> int:
    """Multiplicador total en centésimas. Cada misión tiene un solo rango, así que bajo y maestro se excluyen."""
    multiplier = BASE_MULTIPLIER + get_bonus(report)
    if report.quest_rank is SubRanks.RANGO_BAJO:
        multiplier //= LOW_RANK_DIVISOR
    return multiplier


def points_per_minute(points: float, seconds: float) -> float:
    return points * 60 / seconds


def get_top_rank(game: MonsterHunterGames) -> Ranks:
    """Rango más alto al que se puede llegar en un juego."""
    return TOP_RANKS.get(game, LAST_RANK)


def apply_points(
    rank: Ranks, subrank: SubRanks, exp: int, points: int, top_rank: Ranks = LAST_RANK
) -> tuple[Ranks, SubRanks, int]:
    """Suma o resta los puntos de una caza y devuelve la nueva posición.

    Cada caza sube un subrango como mucho, para que no se salte ninguno. Al subir se
    empieza en 0: los puntos sobrantes se pierden.
    """
    steps = [(r, s) for r in Ranks for s in SubRanks]
    index = steps.index((rank, subrank))
    exp += points

    # En el último subrango posible los puntos se siguen acumulando
    if points > 0 and not is_last_step(rank, subrank, top_rank) and exp >= POINTS_PER_SUBRANK[steps[index][0]]:
        index += 1
        exp = 0
    while index > 0 and exp < 0:
        index -= 1
        exp += POINTS_PER_SUBRANK[steps[index][0]]

    return *steps[index], max(exp, 0)


def progress_key(rank: Ranks, subrank: SubRanks, exp: int) -> tuple[int, int, int]:
    """Clave para ordenar por progreso: rango, subrango y puntos."""
    return list(Ranks).index(rank), list(SubRanks).index(subrank), exp


def total_points(rank: Ranks, subrank: SubRanks, exp: int) -> int:
    """Puntos desde el principio: lo que costaron los subrangos superados y los actuales."""
    position = (list(Ranks).index(rank), list(SubRanks).index(subrank))
    previous = sum(
        cost
        for i, cost in enumerate(POINTS_PER_SUBRANK.values())
        for j in range(len(SubRanks))
        if (i, j) < position
    )
    return previous + exp


def is_last_step(rank: Ranks, subrank: SubRanks, top_rank: Ranks = LAST_RANK) -> bool:
    return rank is top_rank and subrank is list(SubRanks)[-1]
