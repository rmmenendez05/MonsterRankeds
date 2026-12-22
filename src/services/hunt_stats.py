"""Estadísticas de rendimiento a partir del historial de cazas."""

import unicodedata
from collections import Counter
from collections.abc import Callable, Hashable
from dataclasses import dataclass

from models.hunt import Hunt, Weapons
from models.user import MonsterHunterGames
from services.display_names import format_name


@dataclass(frozen=True)
class HuntStats:
    hunts: int
    wins: int
    points: int
    deaths: int
    best: int
    favorite_monster: str

    @property
    def win_rate(self) -> float:
        return self.wins / self.hunts


def calculate_stats(hunts: list[Hunt]) -> HuntStats | None:
    if not hunts:
        return None
    return HuntStats(
        hunts=len(hunts),
        wins=sum(hunt.report.won for hunt in hunts),
        points=sum(hunt.points for hunt in hunts),
        deaths=sum(hunt.report.deaths for hunt in hunts),
        best=max(hunt.points for hunt in hunts),
        favorite_monster=Counter(hunt.report.monster for hunt in hunts).most_common(1)[0][0],
    )


@dataclass(frozen=True)
class Favorites:
    """Lo que la tarjeta muestra de un juego. None si no hay datos."""

    monster: str | None
    weapon: Weapons | None


def get_favorites(hunts: list[Hunt]) -> dict[MonsterHunterGames, Favorites]:
    """Monstruo más cazado y arma más usada de cada juego con cazas.

    Solo las victorias cuentan como monstruos cazados, con todos los de la misión. El arma
    cuenta en todas las partidas; las cazas antiguas no la guardaban.
    """
    monsters: dict[MonsterHunterGames, Counter] = {}
    weapons: dict[MonsterHunterGames, Counter] = {}
    for hunt in hunts:
        report = hunt.report
        monsters.setdefault(report.game, Counter())
        weapons.setdefault(report.game, Counter())
        if report.won:
            monsters[report.game].update(report.monsters)
        if report.weapon:
            weapons[report.game][report.weapon] += 1
    return {
        game: Favorites(
            _most_used(monsters, game, str), _most_used(weapons, game, format_name)
        )
        for game in monsters
    }


def _most_used[T: Hashable](
    counts: dict[MonsterHunterGames, Counter], game: MonsterHunterGames, name: Callable[[T], str]
) -> T | None:
    """El más usado en el juego; si empatan, el más usado en los demás y luego por nombre."""
    here = counts[game]
    elsewhere = sum((c for other, c in counts.items() if other != game), Counter())
    return min(
        here,
        key=lambda item: (-here[item], -elsewhere[item], _sort_key(name(item))),
        default=None,
    )


def _sort_key(name: str) -> str:
    """Orden alfabético sin distinguir tildes ni mayúsculas: «Ébano» va antes que «Fatalis»."""
    decomposed = unicodedata.normalize("NFD", name.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))
