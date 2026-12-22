import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from models.user import MonsterHunterGames, SubRanks


class HuntTypes(StrEnum):
    NORMAL                  = "NORMAL"
    CURTIDO                 = "CURTIDO"
    ARCHICURTIDO            = "ARCHICURTIDO"


class Weapons(StrEnum):
    GRAN_ESPADA             = "GRAN_ESPADA"
    ESPADA_LARGA            = "ESPADA_LARGA"
    ESPADA_Y_ESCUDO         = "ESPADA_Y_ESCUDO"
    ESPADAS_DOBLES          = "ESPADAS_DOBLES"
    MARTILLO                = "MARTILLO"
    CORNAMUSA               = "CORNAMUSA"
    LANZA                   = "LANZA"
    LANZA_PISTOLA           = "LANZA_PISTOLA"
    HACHA_ESPADA            = "HACHA_ESPADA"
    HACHA_CARGADA           = "HACHA_CARGADA"
    GLAIVE_INSECTO          = "GLAIVE_INSECTO"
    BALLESTA_LIGERA         = "BALLESTA_LIGERA"
    BALLESTA_PESADA         = "BALLESTA_PESADA"
    ARCO                    = "ARCO"


# Lo que cuenta el jugador sobre su caza
@dataclass
class HuntReport:
    game: MonsterHunterGames
    monster: str
    hunt_type: HuntTypes
    quest_rank: SubRanks
    won: bool
    deaths: int
    solo: bool
    multiple_targets: bool
    # Los otros monstruos de una misión de varios objetivos. Las cazas antiguas no los tienen
    extra_monsters: list[str] = field(default_factory=list)
    weapon: Weapons | None = None  # vacía en las cazas antiguas

    @property
    def monsters(self) -> list[str]:
        return [self.monster, *self.extra_monsters]


# Caza guardada en la base de datos, con los puntos que dio o quitó
@dataclass
class Hunt:
    id: uuid.UUID
    user_id: uuid.UUID
    report: HuntReport
    points: int
    created_at: datetime
