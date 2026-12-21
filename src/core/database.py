import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from core.constants import DATABASE_FILE

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          TEXT PRIMARY KEY,
    discord_id  INTEGER NOT NULL UNIQUE,
    username    TEXT NOT NULL,
    games       TEXT NOT NULL DEFAULT '[]',  -- lista en JSON
    activity    INTEGER NOT NULL DEFAULT 0  -- de aquí salen el RC y el RM
);

CREATE TABLE IF NOT EXISTS characters (
    user_id     TEXT NOT NULL REFERENCES users(id),
    game        TEXT NOT NULL,
    name        TEXT NOT NULL,
    rank        TEXT NOT NULL,
    subrank     TEXT NOT NULL,
    rank_exp    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, game)  -- un personaje por juego
);

CREATE TABLE IF NOT EXISTS hunts (
    id                TEXT PRIMARY KEY,
    user_id           TEXT NOT NULL REFERENCES users(id),
    game              TEXT NOT NULL,
    monster           TEXT NOT NULL,
    hunt_type         TEXT NOT NULL,
    quest_rank        TEXT NOT NULL,
    won               INTEGER NOT NULL,
    deaths            INTEGER NOT NULL,
    players           INTEGER,  -- vacío en las cazas antiguas en grupo
    duration_seconds  INTEGER,  -- vacío en las cazas antiguas
    nine_stars        INTEGER NOT NULL DEFAULT 0,
    multiple_targets  INTEGER NOT NULL,
    points            INTEGER NOT NULL,
    created_at        TEXT NOT NULL  -- fecha UTC
);
"""


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Abre una conexión: confirma los cambios al salir, o los deshace si hay un error."""
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_database() -> None:
    """Crea el archivo y las tablas si todavía no existen."""
    DATABASE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        _move_rank_to_characters(conn)
        _replace_solo_with_players(conn)
        _separate_nine_stars(conn)
        _add_activity(conn)
        conn.executescript(SCHEMA)


def _replace_solo_with_players(conn: sqlite3.Connection) -> None:
    """Migra las cazas antiguas, que solo guardaban si se jugó en solitario."""
    hunt_columns = {row["name"] for row in conn.execute("PRAGMA table_info(hunts)")}
    if "solo" not in hunt_columns:
        return

    conn.execute("BEGIN")
    conn.execute("ALTER TABLE hunts ADD COLUMN players INTEGER")
    conn.execute("ALTER TABLE hunts ADD COLUMN duration_seconds INTEGER")
    conn.execute("UPDATE hunts SET players = 1 WHERE solo = 1")
    conn.execute("ALTER TABLE hunts DROP COLUMN solo")
    conn.commit()


def _add_activity(conn: sqlite3.Connection) -> None:
    """Migra las bases anteriores al RC y al RM."""
    user_columns = {row["name"] for row in conn.execute("PRAGMA table_info(users)")}
    if user_columns and "activity" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN activity INTEGER NOT NULL DEFAULT 0")


def _separate_nine_stars(conn: sqlite3.Connection) -> None:
    """Migra las cazas antiguas, donde «curtido de 9 estrellas» era una dificultad más."""
    hunt_columns = {row["name"] for row in conn.execute("PRAGMA table_info(hunts)")}
    if not hunt_columns or "nine_stars" in hunt_columns:
        return

    conn.execute("BEGIN")
    conn.execute("ALTER TABLE hunts ADD COLUMN nine_stars INTEGER NOT NULL DEFAULT 0")
    conn.execute(
        "UPDATE hunts SET hunt_type = 'CURTIDO', nine_stars = 1"
        " WHERE hunt_type = 'CURTIDO_9_ESTRELLAS'"
    )
    conn.commit()


def _move_rank_to_characters(conn: sqlite3.Connection) -> None:
    """Migra las bases antiguas, donde el rango era de la cuenta y no de cada juego."""
    user_columns = {row["name"] for row in conn.execute("PRAGMA table_info(users)")}
    if "rank" not in user_columns:
        return

    conn.execute("BEGIN")
    has_characters = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'characters'"
    ).fetchone()
    if has_characters:
        conn.execute("ALTER TABLE characters ADD COLUMN rank TEXT NOT NULL DEFAULT ''")
        conn.execute("ALTER TABLE characters ADD COLUMN subrank TEXT NOT NULL DEFAULT ''")
        conn.execute("ALTER TABLE characters ADD COLUMN rank_exp INTEGER NOT NULL DEFAULT 0")
        conn.execute(
            "UPDATE characters SET (rank, subrank, rank_exp) ="
            " (SELECT rank, subrank, rank_exp FROM users WHERE users.id = characters.user_id)"
        )
    for column in ("rank", "subrank", "rank_exp"):
        conn.execute(f"ALTER TABLE users DROP COLUMN {column}")
    conn.commit()
