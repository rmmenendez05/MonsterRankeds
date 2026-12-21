from enum import StrEnum
from dataclasses import dataclass
import uuid

class Ranks(StrEnum):
    PAPEL_CON_DIARREA       = "PAPEL_CON_DIARREA"
    BOLA_DE_LEFA            = "BOLA_DE_LEFA"
    NIGGERGIGANTE           = "NIGGERGIGANTE"
    MACHALITA               = "MACHALITA"
    BUFAS_DE_MITSUHA        = "BUFAS_DE_MITSUHA"
    LA_PRUEBA_DEL_VIRGEN    = "LA_PRUEBA_DEL_VIRGEN"
    FA_DE_RAJANG            = "FA_DE_RAJANG"
    EL_SI_DE_FATALIS        = "EL_SI_DE_FATALIS"

class SubRanks(StrEnum):
    RANGO_BAJO              = "RANGO_BAJO"
    RANGO_ALTO              = "RANGO_ALTO"
    RANGO_MAESTRO           = "RANGO_MAESTRO"

class MonsterHunterGames(StrEnum):
    MH_WORLD                = "MH_WORLD"
    MH_RISE                 = "MH_RISE"
    MH_WILDS                = "MH_WILDS"

# Esquema de usuario dentro de la base de datos
@dataclass
class User():
    id:         uuid.UUID
    discord_id: int
    username:   str
    games:      list[MonsterHunterGames]
    activity:   int = 0

    @property
    def hunter_id(self) -> str:
        # El ID de cazador es la mencion de Discord del usuario
        return f"<@{self.discord_id}>"
