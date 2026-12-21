import discord

from services.activity import ActivityService


class ActivityController:
    """Escucha los mensajes del servidor para sumar actividad. No lee su contenido."""

    def __init__(self, service: ActivityService):
        self.service = service

    def register(self, bot: discord.Client) -> None:
        @bot.event
        async def on_message(message: discord.Message) -> None:
            # Ni bots ni mensajes privados: solo cuenta la actividad en el servidor
            if message.guild and not message.author.bot:
                self.service.record_message(message.author.id)
