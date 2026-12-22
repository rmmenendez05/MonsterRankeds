import asyncio
from io import BytesIO

import discord
from discord import app_commands

from controller.options import GameOption
from controller.responses import read_avatar, send_account_not_found, send_card
from models.character import Character
from models.user import MonsterHunterGames
from services.display_names import GAME_NAMES, SHORT_GAME_NAMES, points_text
from services.hunt_service import HuntService
from services.ranking import progress_key, total_points
from services.ranking_card import RankingRow, render_ranking_card
from services.user_service import (
    AccountAlreadyExistsError,
    AccountNotFoundError,
    UserService,
)

RANKING_LENGTH = 10
ALL_GAMES = "ALL"
ALL_GAMES_NAME = "Todos los juegos"


class UserController:
    """Recibe las peticiones de Discord, llama al servicio y responde."""

    def __init__(self, service: UserService, hunts: HuntService):
        self.service = service
        self.hunts = hunts  # para el monstruo y el arma favoritos de la tarjeta

    def register(self, tree: app_commands.CommandTree) -> None:
        @tree.command(name="login", description="Crea tu cuenta")
        async def login(interaction: discord.Interaction) -> None:
            await self.login(interaction)

        @tree.command(name="profile", description="Muestra tu perfil o el de otro jugador")
        @app_commands.describe(usuario="Jugador que quieres ver. Déjalo vacío para ver el tuyo")
        async def profile(
            interaction: discord.Interaction, usuario: discord.User | None = None
        ) -> None:
            await self.profile(interaction, usuario or interaction.user)

        @tree.command(name="link", description="Vincula tu personaje a tu cuenta")
        @app_commands.describe(
            juego="Juego del personaje", nombre="Nombre de tu personaje en el juego"
        )
        async def link(
            interaction: discord.Interaction,
            juego: GameOption,
            nombre: app_commands.Range[str, 1, 32],
        ) -> None:
            await self.link(interaction, juego, nombre)

        @tree.command(name="ranking", description="Muestra la clasificación de un juego")
        @app_commands.describe(juego="Un juego, o todos sumados")
        @app_commands.choices(
            juego=[
                app_commands.Choice(name=ALL_GAMES_NAME, value=ALL_GAMES),
                *(app_commands.Choice(name=GAME_NAMES[g], value=g.value) for g in MonsterHunterGames),
            ]
        )
        async def ranking(interaction: discord.Interaction, juego: str) -> None:
            game = None if juego == ALL_GAMES else MonsterHunterGames(juego)
            await self.ranking(interaction, game)

    async def login(self, interaction: discord.Interaction) -> None:
        try:
            user = self.service.login(interaction.user.id, interaction.user.name)
        except AccountAlreadyExistsError:
            await interaction.response.send_message(
                "No puedes usar `/login`: ya tienes una cuenta.", ephemeral=True
            )
            return

        embed = discord.Embed(
            title="¡Bienvenido a MonsterRankeds!",
            description=(
                f"Hola, {user.hunter_id}. Tu cuenta ya está creada.\n"
                "Usa `/link` para vincular tu personaje y empezar en el rango inicial de ese juego."
            ),
            color=discord.Color.green(),
        )
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def profile(
        self, interaction: discord.Interaction, target: discord.User | discord.Member
    ) -> None:
        try:
            user, characters = self.service.get_profile(target.id)
        except AccountNotFoundError:
            if target.id == interaction.user.id:
                await send_account_not_found(interaction)
            else:
                await interaction.response.send_message(
                    f"{target.mention} todavía no tiene cuenta.",
                    ephemeral=True,
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            return

        await send_card(
            interaction,
            user,
            characters,
            f"Perfil de {user.hunter_id}",
            self.hunts.get_favorites(user),
            avatar_of=target,
        )

    async def link(
        self, interaction: discord.Interaction, game: MonsterHunterGames, name: str
    ) -> None:
        try:
            user, character = self.service.link(interaction.user.id, game, name)
        except AccountNotFoundError:
            await send_account_not_found(interaction)
            return

        await send_card(
            interaction,
            user,
            [character],
            f"¡Personaje vinculado! Perfil de {user.hunter_id} en {GAME_NAMES[game]}",
            self.hunts.get_favorites(user),
        )

    async def ranking(
        self, interaction: discord.Interaction, game: MonsterHunterGames | None
    ) -> None:
        """Clasificación de un juego o, sin juego, la suma de todos."""
        title = GAME_NAMES[game] if game else ALL_GAMES_NAME
        if game:
            entries = [
                (user, character, points_text(character), "")
                for user, character in self.service.get_ranking(game)
            ]
        else:
            entries = [
                (user, *self._summarize(characters))
                for user, characters in self.service.get_global_ranking()
            ]
        if not entries:
            await interaction.response.send_message(
                "Todavía no hay nadie en este ranking. Usa `/link` para ser el primero.",
                ephemeral=True,
            )
            return

        # Lo ve todo el canal. Descargar los avatares puede tardar más de 3 segundos
        await interaction.response.defer()
        shown = {
            position: entry
            for position, entry in enumerate(entries, start=1)
            if position <= RANKING_LENGTH or entry[0].discord_id == interaction.user.id
        }
        avatars = await asyncio.gather(
            *(self._find_avatar(interaction, user.discord_id) for user, *_ in shown.values())
        )
        rows = [
            RankingRow(position, user.username, character, points, detail)
            for position, (user, character, points, detail) in shown.items()
        ]
        image = await asyncio.to_thread(
            render_ranking_card, title, rows, len(entries), dict(zip(shown, avatars))
        )
        await interaction.followup.send(file=discord.File(BytesIO(image), filename="ranking.png"))

    @staticmethod
    def _summarize(characters: list[Character]) -> tuple[Character, str, str]:
        """Personaje de más rango, puntos sumados y desglose por juego."""
        best = max(characters, key=lambda c: progress_key(c.rank, c.subrank, c.rank_exp))
        points = {c.game: total_points(c.rank, c.subrank, c.rank_exp) for c in characters}
        detail = ", ".join(
            f"{name} {points[game]}" for game, name in SHORT_GAME_NAMES.items() if game in points
        )
        return best, f"{sum(points.values())} puntos", detail

    @staticmethod
    async def _find_avatar(interaction: discord.Interaction, discord_id: int) -> bytes | None:
        client = interaction.client
        try:
            user = client.get_user(discord_id) or await client.fetch_user(discord_id)
        except discord.HTTPException:
            return None
        return await read_avatar(user)
