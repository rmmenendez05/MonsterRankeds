import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from models.user import MonsterHunterGames, SubRanks


class HuntTypes(StrEnum):
    NORMAL                  = "NORMAL"
    CURTIDO                 = "CURTIDO"
    ARCHICURTIDO            = "ARCHICURTIDO"


# Lo que cuenta el jugador sobre su caza
@dataclass
class HuntReport:
    game: MonsterHunterGames
    monster: str
    hunt_type: HuntTypes
    quest_rank: SubRanks
    won: bool
    deaths: int
    players: int | None  # vacío en cazas antiguas en grupo
    duration_seconds: int | None  # vacío en cazas antiguas
    nine_stars: bool  # curtido de 9 o 10 estrellas
    multiple_targets: bool

    @property
    def solo(self) -> bool:
        return self.players == 1


# Caza guardada en la base de datos, con los puntos que dio o quitó
@dataclass
class Hunt:
    id: uuid.UUID
    user_id: uuid.UUID
    report: HuntReport
    points: int
    created_at: datetime
