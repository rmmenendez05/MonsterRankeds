import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from models.user import MonsterHunterGames, SubRanks


class HuntTypes(StrEnum):
    NORMAL                  = "NORMAL"
    CURTIDO                 = "CURTIDO"
    ARCHICURTIDO            = "ARCHICURTIDO"


# Misiones que no dan ni quitan puntos, por ser demasiado fáciles de repetir
EXCLUDED_QUESTS = {"Aquí no hay quien viva"}
MAX_MONSTERS = 4


# Lo que cuenta el jugador sobre su caza
@dataclass
class HuntReport:
    game: MonsterHunterGames
    hunt_type: HuntTypes
    quest_rank: SubRanks
    won: bool
    deaths: int
    solo: bool
    monsters: int = 1  # cuántos monstruos tenía la misión, de 1 a MAX_MONSTERS

    @property
    def multiple_targets(self) -> bool:
        return self.monsters > 1


# Caza guardada en la base de datos, con los puntos que dio o quitó
@dataclass
class Hunt:
    id: uuid.UUID
    user_id: uuid.UUID
    report: HuntReport
    points: int
    created_at: datetime
