"""Estadísticas de rendimiento a partir del historial de cazas."""

from collections import Counter
from dataclasses import dataclass

from models.hunt import Hunt
from services.ranking import points_per_minute


@dataclass(frozen=True)
class HuntStats:
    hunts: int
    wins: int
    points: int
    deaths: int
    best: int
    seconds: int
    points_per_minute: float | None  # None si ninguna caza tiene tiempo
    favorite_monster: str

    @property
    def win_rate(self) -> float:
        return self.wins / self.hunts


def calculate_stats(hunts: list[Hunt]) -> HuntStats | None:
    if not hunts:
        return None
    # Las cazas antiguas no guardaban el tiempo: no cuentan para los puntos por minuto
    timed = [hunt for hunt in hunts if hunt.report.duration_seconds]
    seconds = sum(hunt.report.duration_seconds for hunt in timed)
    return HuntStats(
        hunts=len(hunts),
        wins=sum(hunt.report.won for hunt in hunts),
        points=sum(hunt.points for hunt in hunts),
        deaths=sum(hunt.report.deaths for hunt in hunts),
        best=max(hunt.points for hunt in hunts),
        seconds=seconds,
        points_per_minute=(
            points_per_minute(sum(hunt.points for hunt in timed), seconds) if timed else None
        ),
        favorite_monster=Counter(hunt.report.monster for hunt in hunts).most_common(1)[0][0],
    )
