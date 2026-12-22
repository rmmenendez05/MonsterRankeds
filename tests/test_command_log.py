"""Cada comando que se usa queda apuntado en data/logs."""

import logging
from datetime import date, timedelta
from unittest.mock import patch

from discord import app_commands

from core.command_log import DAYS_KEPT, log, setup_command_log
from core.constants import DATABASE_FILE, LOGS_DIR

from tests.command_test_case import ANA, BETO, CommandTestCase


TODAY = date(2026, 12, 22)


class CommandLogTests(CommandTestCase):
    command = "ping"

    def setUp(self):
        super().setUp()
        self.folder = self.file.parent / "logs"
        self.today = TODAY
        self.start_logging()
        # Los errores no salen por la consola de los tests
        for logger in (log, logging.getLogger("discord")):
            patcher = patch.object(logger, "propagate", False)
            patcher.start()
            self.addCleanup(patcher.stop)

    def start_logging(self) -> logging.Handler:
        handler = setup_command_log(self.folder, today=lambda: self.today)
        self.addCleanup(_remove, handler)
        return handler

    def lines(self, day: date = TODAY) -> list[str]:
        return (self.folder / f"{day:%Y-%m-%d}.log").read_text(encoding="utf-8").splitlines()

    def test_logs_live_inside_data(self):
        self.assertEqual(LOGS_DIR, DATABASE_FILE.parent / "logs")

    def test_creates_the_folder(self):
        self.assertTrue(self.folder.is_dir())

    def test_file_is_named_after_the_day(self):
        self.run_command()
        self.assertEqual([f.name for f in self.folder.iterdir()], ["2026-12-22.log"])

    def test_each_day_starts_a_new_file(self):
        self.run_command()
        self.today = TODAY + timedelta(days=1)
        self.run_command()
        self.run_command()
        self.assertEqual(len(self.lines(TODAY)), 1)
        self.assertEqual(len(self.lines(self.today)), 2)

    def test_old_files_are_deleted(self):
        kept = self.folder / f"{TODAY - timedelta(days=DAYS_KEPT):%Y-%m-%d}.log"
        deleted = self.folder / f"{TODAY - timedelta(days=DAYS_KEPT + 1):%Y-%m-%d}.log"
        other = self.folder / "notas.txt"  # lo que no es un log del bot no se toca
        for file in (kept, deleted, other):
            file.write_text("antiguo\n", encoding="utf-8")
        self.run_command()
        self.assertTrue(kept.exists())
        self.assertFalse(deleted.exists())
        self.assertTrue(other.exists())

    def test_each_command_adds_a_line(self):
        self.run_command()
        self.run_command("profile", by=BETO)
        first, second = self.lines()
        self.assertIn(f"/ping por ana ({ANA})", first)
        self.assertIn(f"/profile por beto ({BETO})", second)

    def test_lines_start_with_date_and_time(self):
        self.run_command()
        (line,) = self.lines()
        self.assertRegex(line, r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} ")

    def test_options_are_logged(self):
        self.run_command("link", juego="MH_WORLD", nombre="Ana")
        (line,) = self.lines()
        self.assertIn("juego=MH_WORLD", line)
        self.assertIn("nombre=Ana", line)

    def test_commands_are_logged_even_when_rejected(self):
        # Sin cuenta, /profile responde con un aviso, pero se ha usado igual
        self.run_command("profile")
        self.assertEqual(len(self.lines()), 1)

    def test_autocomplete_is_not_logged(self):
        self.run_command("login")
        self.command = "hunt"
        self.autocomplete("monstruo", juego="MH_WORLD", monstruo="rath")
        self.assertEqual(len(self.lines()), 1)

    def test_failures_are_logged(self):
        with (
            patch("services.user_service.UserService.login", side_effect=RuntimeError("roto")),
            self.assertRaises(app_commands.CommandInvokeError),
        ):
            self.run_command("login")
        text = "\n".join(self.lines())
        self.assertIn(f"ERROR en /login por ana ({ANA})", text)
        self.assertIn("RuntimeError: roto", text)

    def test_discord_errors_are_logged(self):
        """Por ejemplo, un fallo en el autocompletado, que discord.py no deja llegar al comando."""
        logging.getLogger("discord.app_commands.tree").error("Ignoring exception in autocomplete")
        (line,) = self.lines()
        self.assertIn("ERROR discord.app_commands.tree: Ignoring exception in autocomplete", line)

    def test_only_discord_errors_are_logged(self):
        # Al crear el bot avisa de que no hay voz: no interesa en cada arranque
        logging.getLogger("discord.client").info("Conectado")
        logging.getLogger("discord.client").warning("PyNaCl is not installed")
        self.run_command()
        (line,) = self.lines()
        self.assertIn("/ping por ana", line)

    def test_keeps_previous_lines_after_a_restart(self):
        self.run_command()
        for handler in list(log.handlers):
            _remove(handler)  # también lo quita de discord
        self.start_logging()  # el bot vuelve a arrancar
        self.run_command()
        self.assertEqual(len(self.lines()), 2)


def _remove(handler: logging.Handler) -> None:
    for logger in (log, logging.getLogger("discord")):
        logger.removeHandler(handler)
    handler.close()  # en Windows, el archivo abierto no deja borrar la carpeta temporal
