"""Respuestas de Discord que comparten varios controladores."""

import asyncio
from io import BytesIO

import discord

from models.character import Character
from models.user import MonsterHunterGames, User
from services.hunt_stats import Favorites
from services.profile_card import render_profile_card


async def send_account_not_found(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(
        "Todavía no tienes cuenta. Usa `/login` para crearla.", ephemeral=True
    )


async def read_avatar(user: discord.User | discord.Member) -> bytes | None:
    """Descarga el avatar. Si falla devuelve None, y la tarjeta usa la inicial del nombre."""
    try:
        return await user.display_avatar.replace(size=256, static_format="png").read()
    except discord.HTTPException:
        return None


async def send_card(
    interaction: discord.Interaction,
    user: User,
    characters: list[Character],
    message: str,
    favorites: dict[MonsterHunterGames, Favorites],
    avatar_of: discord.User | discord.Member | None = None,
) -> None:
    """Envía la tarjeta con el avatar indicado o, si no, el de quien usó el comando."""
    avatar_owner = avatar_of or interaction.user
    # Descargar el avatar puede tardar: esto evita el límite de 3 segundos de Discord
    await interaction.response.defer(ephemeral=True)
    avatar = await read_avatar(avatar_owner)
    image = await asyncio.to_thread(
        render_profile_card, user, characters, avatar, favorites=favorites
    )
    file = discord.File(BytesIO(image), filename="perfil.png")
    await interaction.followup.send(
        message, file=file, ephemeral=True, allowed_mentions=discord.AllowedMentions.none()
    )
