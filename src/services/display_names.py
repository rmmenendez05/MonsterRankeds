"""Cómo se muestran los juegos, los rangos y los puntos."""

from models.character import Character
from models.user import MonsterHunterGames, Ranks
from services.ranking import POINTS_PER_SUBRANK, get_top_rank, is_last_step

GAME_NAMES = {
    MonsterHunterGames.MH_WORLD: "Monster Hunter: World",
    MonsterHunterGames.MH_RISE: "Monster Hunter Rise",
    MonsterHunterGames.MH_WILDS: "Monster Hunter Wilds",
}
# Rangos que se muestran con un nombre distinto al que tienen en el código
RANK_LABELS = {Ranks.NIGGERGIGANTE: "Nergigante"}
SHORT_GAME_NAMES = {
    MonsterHunterGames.MH_WORLD: "World",
    MonsterHunterGames.MH_RISE: "Rise",
    MonsterHunterGames.MH_WILDS: "Wilds",
}


def format_name(value: str) -> str:
    return value.replace("_", " ").capitalize()


def monsters_text(count: int) -> str:
    return "1 monstruo" if count == 1 else f"{count} monstruos"


def rank_name(rank: Ranks) -> str:
    return RANK_LABELS.get(rank, format_name(rank))


def points_text(character: Character) -> str:
    if is_last_step(character.rank, character.subrank, get_top_rank(character.game)):
        return f"{character.rank_exp} puntos"
    return f"{character.rank_exp} / {POINTS_PER_SUBRANK[character.rank]} puntos"
