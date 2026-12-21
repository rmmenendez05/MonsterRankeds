"""Ejecuta los comandos como si los enviara Discord, sin conexión y con una base temporal.

Pasa por el árbol de comandos real, así que también prueba las opciones, las conversiones y
el autocompletado. Solo se simulan el envío de respuestas y la descarga de avatares.
"""

import asyncio
from dataclasses import dataclass, field
from io import BytesIO
from unittest.mock import patch

import discord
from discord import app_commands
from PIL import Image

from core import database
from main import MonsterRankedsBot, register_commands

from tests.test_hunt_service import DatabaseTestCase

ANA, BETO = 77, 88
USERNAMES = {ANA: "ana", BETO: "beto"}


@dataclass
class Reply:
    """Lo que vería el usuario."""

    text: str = ""
    embed: discord.Embed | None = None
    image: Image.Image | None = None
    ephemeral: bool = False
    choices: list[str] = field(default_factory=list)


class CommandTestCase(DatabaseTestCase):
    # Comando que prueba la clase. Un test comprueba que ninguno se quede sin su clase
    command: str

    def setUp(self):
        super().setUp()
        database.init_database()

    def run_command(self, name: str | None = None, *, by: int = ANA, **options) -> Reply:
        """Ejecuta un comando (por defecto, el de la clase) y devuelve su única respuesta."""
        return asyncio.run(self._send(name or self.command, by, options))

    def autocomplete(self, focused: str, **options) -> list[str]:
        return asyncio.run(self._send(self.command, ANA, options, focused)).choices

    async def _send(
        self, name: str, user_id: int, options: dict, focused: str | None = None
    ) -> Reply:
        bot = MonsterRankedsBot()
        register_commands(bot)
        definition = bot.tree.get_command(name).to_dict(bot.tree)
        is_autocomplete = focused is not None
        if not is_autocomplete:
            self._check_options(definition, options)
        interaction = discord.Interaction(
            data=_build_payload(definition, user_id, options, focused), state=bot._connection
        )

        replies: list[Reply] = []
        errors: list[Exception] = []
        deferred: list[bool] = []

        async def send_message(response, content=None, *, embed=None, ephemeral=False, **_):
            self.assertFalse(deferred, "Tras defer() hay que responder con followup")
            replies.append(Reply(content or "", embed, ephemeral=ephemeral))

        async def defer(response, *, ephemeral=False, **_):
            self.assertFalse(deferred or replies, "La petición ya estaba respondida")
            deferred.append(ephemeral)

        async def send_followup(webhook, content=None, *, file=None, **_):
            self.assertTrue(deferred, "followup necesita un defer() antes")
            image = Image.open(BytesIO(file.fp.read())) if file else None
            # Discord aplica a la primera respuesta la visibilidad elegida en defer()
            replies.append(Reply(content or "", image=image, ephemeral=deferred[0]))

        async def send_choices(response, choices):
            replies.append(Reply(choices=[choice.value for choice in choices]))

        async def on_error(tree, _, error):
            errors.append(error)

        async def read_avatar(asset):
            return _make_avatar()

        async def fetch_user(client, discord_id):
            return discord.User(state=client._connection, data=_user_data(discord_id))

        with (
            patch.object(discord.InteractionResponse, "send_message", send_message),
            patch.object(discord.InteractionResponse, "defer", defer),
            patch.object(discord.InteractionResponse, "autocomplete", send_choices),
            patch.object(discord.Webhook, "send", send_followup),
            patch.object(app_commands.CommandTree, "on_error", on_error),
            patch.object(discord.Asset, "read", read_avatar),
            patch.object(discord.Client, "fetch_user", fetch_user),
        ):
            await bot.tree._call(interaction)

        for error in errors:
            # Una opción mal escrita es un error esperado: el comando avisa al usuario
            if not isinstance(error, app_commands.TransformerError):
                raise error
        self.assertEqual(len(replies), 1, f"/{name} debe responder exactamente una vez")
        return replies[0]

    def _check_options(self, definition: dict, options: dict) -> None:
        """Lo que Discord ya rechaza antes de avisar al bot."""
        known = {option["name"]: option for option in definition["options"]}
        self.assertLessEqual(options.keys(), known.keys(), "Opciones que no existen")
        required = {name for name, option in known.items() if option.get("required")}
        self.assertLessEqual(required, options.keys(), "Faltan opciones obligatorias")
        for name, value in options.items():
            choices = [choice["value"] for choice in known[name].get("choices", [])]
            if choices:
                self.assertIn(value, choices)


def _build_payload(definition: dict, user_id: int, options: dict, focused: str | None) -> dict:
    types = {option["name"]: option["type"] for option in definition["options"]}
    sent = []
    users = {}
    for name, value in options.items():
        if types[name] == discord.AppCommandOptionType.user.value:
            users[str(value)] = _user_data(value)
            value = str(value)
        sent.append({"name": name, "type": types[name], "value": value})
        if name == focused:
            sent[-1]["focused"] = True
    kind = (
        discord.InteractionType.autocomplete
        if focused
        else discord.InteractionType.application_command
    )
    return {
        "id": "1",
        "application_id": "2",
        "type": kind.value,
        "token": "token-de-prueba",
        "version": 1,
        "attachment_size_limit": 10_000_000,
        "user": _user_data(user_id),
        "data": {
            "id": "3",
            "type": 1,
            "name": definition["name"],
            "options": sent,
            "resolved": {"users": users},
        },
    }


def _user_data(discord_id: int) -> dict:
    return {
        "id": str(discord_id),
        "username": USERNAMES[discord_id],
        "discriminator": "0",
        "global_name": None,
        "avatar": None,
    }


def _make_avatar() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (256, 256), "#446688").save(buffer, "PNG")
    return buffer.getvalue()
