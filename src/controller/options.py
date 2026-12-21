"""Opciones de los comandos que comparten varios controladores."""

import discord
from discord import app_commands

from models.user import MonsterHunterGames
from services.display_names import GAME_NAMES


class GameTransformer(app_commands.Transformer):
    """Lista de juegos: el usuario ve el título completo y el bot recibe el enum."""

    @property
    def choices(self) -> list[app_commands.Choice[str]]:
        return [app_commands.Choice(name=GAME_NAMES[g], value=g.value) for g in MonsterHunterGames]

    async def transform(self, interaction: discord.Interaction, value: str) -> MonsterHunterGames:
        return MonsterHunterGames(value)


GameOption = app_commands.Transform[MonsterHunterGames, GameTransformer]
