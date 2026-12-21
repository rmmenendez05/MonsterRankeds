import uuid
from dataclasses import dataclass

from models.user import MonsterHunterGames, Ranks, SubRanks


# Personaje de un usuario: uno por juego, cada uno con su propio rango
@dataclass
class Character:
    user_id: uuid.UUID
    game: MonsterHunterGames
    name: str
    rank: Ranks
    subrank: SubRanks
    rank_exp: int
