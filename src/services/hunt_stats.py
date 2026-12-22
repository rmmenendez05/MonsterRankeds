"""Estadísticas de rendimiento a partir del historial de cazas."""

from dataclasses import dataclass

from models.hunt import Hunt


@dataclass(frozen=True)
class HuntStats:
    hunts: int
    wins: int
    points: int
    deaths: int
    best: int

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
    )
