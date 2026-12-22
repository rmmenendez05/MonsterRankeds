"""Apunta en data/logs cada comando que se usa, con quién lo usó y sus opciones."""

import logging
from collections.abc import Callable
from datetime import date
from pathlib import Path

import discord
from discord import app_commands

DAYS_KEPT = 30  # los archivos de hace más días se borran

log = logging.getLogger("monsterrankeds.commands")
# discord.py se calla algunos fallos, como los del autocompletado: solo los apunta aquí
discord_log = logging.getLogger("discord")


def setup_command_log(folder: Path, today: Callable[[], date] = date.today) -> logging.Handler:
    """Crea la carpeta si hace falta y empieza a escribir en ella."""
    folder.mkdir(parents=True, exist_ok=True)
    handler = DailyFileHandler(folder, today)
    handler.setFormatter(LogFormatter())
    handler.addFilter(_commands_and_discord_problems)
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    discord_log.addHandler(handler)
    return handler


class LogFormatter(logging.Formatter):
    """Los comandos van tal cual; lo de discord.py, con su nivel y de dónde viene."""

    def __init__(self):
        super().__init__("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S")

    def formatMessage(self, record: logging.LogRecord) -> str:
        if record.name.startswith(discord_log.name):
            record.message = f"{record.levelname} {record.name}: {record.message}"
        return super().formatMessage(record)


def _commands_and_discord_problems(record: logging.LogRecord) -> bool:
    """De discord.py solo interesan los errores, no cada conexión ni sus avisos."""
    return not record.name.startswith(discord_log.name) or record.levelno >= logging.ERROR


class DailyFileHandler(logging.Handler):
    """Escribe en un archivo por día, con la fecha como nombre: 2026-12-22.log."""

    def __init__(self, folder: Path, today: Callable[[], date]):
        super().__init__()
        self.folder = folder
        self.today = today
        self.day: date | None = None
        self.stream = None

    def emit(self, record: logging.LogRecord) -> None:
        try:
            day = self.today()
            if day != self.day:
                self._open(day)
            self.stream.write(self.format(record) + "\n")
            self.stream.flush()
        except Exception:
            self.handleError(record)

    def close(self) -> None:
        with self.lock:
            if self.stream:
                self.stream.close()
                self.stream = None
        super().close()

    def _open(self, day: date) -> None:
        if self.stream:
            self.stream.close()
        self.day = day
        self.stream = open(self.folder / f"{day:%Y-%m-%d}.log", "a", encoding="utf-8")
        self._delete_old_files(day)

    def _delete_old_files(self, day: date) -> None:
        for file in self.folder.glob("*.log"):
            try:
                file_day = date.fromisoformat(file.stem)
            except ValueError:
                continue  # no es un log del bot
            if (day - file_day).days > DAYS_KEPT:
                file.unlink()


class LoggedCommandTree(app_commands.CommandTree):
    """Árbol de comandos que apunta cada uso antes de ejecutarlo, y los errores."""

    async def interaction_check(self, interaction: discord.Interaction, /) -> bool:
        # El autocompletado salta con cada tecla: no es un uso del comando
        if interaction.type is discord.InteractionType.application_command:
            log.info("%s%s", _describe(interaction), _format_options(interaction))
        return True

    async def on_error(
        self, interaction: discord.Interaction, error: app_commands.AppCommandError, /
    ) -> None:
        log.error("ERROR en %s", _describe(interaction), exc_info=error)
        await super().on_error(interaction, error)


def _describe(interaction: discord.Interaction) -> str:
    user = interaction.user
    return f"/{interaction.data['name']} por {user.name} ({user.id})"


def _format_options(interaction: discord.Interaction) -> str:
    options = interaction.data.get("options", [])
    text = ", ".join(f"{option['name']}={option['value']}" for option in options)
    return f": {text}" if text else ""
