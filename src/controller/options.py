"""Opciones de los comandos que comparten varios controladores."""

import discord
from discord import app_commands

from models.user import MonsterHunterGames, SubRanks
from services.display_names import GAME_NAMES, format_name


class GameTransformer(app_commands.Transformer):
    """Lista de juegos: el usuario ve el título completo y el bot recibe el enum."""

    @property
    def choices(self) -> list[app_commands.Choice[str]]:
        return [app_commands.Choice(name=GAME_NAMES[g], value=g.value) for g in MonsterHunterGames]

    async def transform(self, interaction: discord.Interaction, value: str) -> MonsterHunterGames:
        return MonsterHunterGames(value)


GameOption = app_commands.Transform[MonsterHunterGames, GameTransformer]


class QuestRankTransformer(app_commands.Transformer):
    """Rango de la misión con su nombre en español: «Rango alto»."""

    @property
    def choices(self) -> list[app_commands.Choice[str]]:
        return [app_commands.Choice(name=format_name(r), value=r.value) for r in SubRanks]

    async def transform(self, interaction: discord.Interaction, value: str) -> SubRanks:
        return SubRanks(value)


QuestRankOption = app_commands.Transform[SubRanks, QuestRankTransformer]
