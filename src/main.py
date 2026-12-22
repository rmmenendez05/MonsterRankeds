import logging

import discord

from controller.activity_controller import ActivityController
from controller.hunt_controller import HuntController
from controller.user_controller import UserController
from core.command_log import LoggedCommandTree, setup_command_log
from core.constants import DISCORD_GUILD_ID, DISCORD_TOKEN, ENV_FILE, LOGS_DIR
from core.database import init_database
from repository.hunt_repository import HuntRepository
from repository.user_repository import UserRepository
from services.activity import ActivityService
from services.hunt_service import HuntService
from services.user_service import UserService

log = logging.getLogger("monsterrankeds")


class MonsterRankedsBot(discord.Client):
    def __init__(self, guild_id: int | None = None):
        # Los comandos de barra no necesitan intents privilegiados
        super().__init__(intents=discord.Intents.default())
        self.tree = LoggedCommandTree(self)
        self.guild_id = guild_id

    async def setup_hook(self) -> None:
        # Registra los comandos en Discord antes de conectarse
        if self.guild_id:
            # En un servidor concreto se actualizan al instante (ideal para desarrollo)
            guild = discord.Object(id=self.guild_id)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
        else:
            synced = await self.tree.sync()
        log.info("%d comando(s) sincronizado(s)", len(synced))

    async def on_ready(self) -> None:
        log.info("Conectado como %s", self.user)


def register_commands(bot: MonsterRankedsBot) -> None:
    """Aquí se definen las órdenes que acepta el bot."""

    @bot.tree.command(name="ping", description="Comprueba si el bot está activo")
    async def ping(interaction: discord.Interaction) -> None:
        await interaction.response.send_message(
            f"¡Pong! ({bot.latency * 1000:.0f} ms)", ephemeral=True
        )

    users = UserRepository()
    hunts = HuntService(users, HuntRepository())
    UserController(UserService(users), hunts).register(bot.tree)
    HuntController(hunts).register(bot.tree)
    ActivityController(ActivityService(users)).register(bot)


def main() -> None:
    discord.utils.setup_logging()
    setup_command_log(LOGS_DIR)

    if not DISCORD_TOKEN:
        raise SystemExit(f"Falta DISCORD_TOKEN en {ENV_FILE}")

    if DISCORD_GUILD_ID and not DISCORD_GUILD_ID.isdigit():
        raise SystemExit("DISCORD_GUILD_ID debe ser un número")

    init_database()

    bot = MonsterRankedsBot(guild_id=int(DISCORD_GUILD_ID) if DISCORD_GUILD_ID else None)
    register_commands(bot)
    bot.run(DISCORD_TOKEN, log_handler=None)  # el logging ya está configurado arriba


if __name__ == "__main__":
    main()
