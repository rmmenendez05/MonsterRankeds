import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT_DIR / ".env"
ICONS_DIR = ROOT_DIR / "src" / "icons"
RANK_ICONS_DIR = ICONS_DIR / "ranks"
LEVEL_ICONS_DIR = ICONS_DIR / "rc-rm"
FONTS_DIR = ROOT_DIR / "src" / "fonts"
DATABASE_FILE = ROOT_DIR / "data" / "monsterrankeds.db"
LOGS_DIR = ROOT_DIR / "data" / "logs"
load_dotenv(ENV_FILE)

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
# Opcional: servidor de pruebas donde los comandos se actualizan al instante
DISCORD_GUILD_ID = os.getenv("DISCORD_GUILD_ID")
