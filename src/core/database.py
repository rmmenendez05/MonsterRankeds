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
    -- monster, extra_monsters y weapon solo se rellenaban en las cazas antiguas
    monster           TEXT NOT NULL,
    extra_monsters    TEXT NOT NULL DEFAULT '[]',  -- lista en JSON
    weapon            TEXT,
    monster_count     INTEGER NOT NULL DEFAULT 1,
    hunt_type         TEXT NOT NULL,
    quest_rank        TEXT NOT NULL,
    won               INTEGER NOT NULL,
    deaths            INTEGER NOT NULL,
    solo              INTEGER NOT NULL,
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
    """Crea el archivo y las tablas si todavía no existen, y pone al día las que ya hay.

    Al poner al día solo se añaden columnas: lo guardado no se borra ni se cambia. Las
    columnas que ya no se usan (players, duration_seconds, nine_stars, monster,
    extra_monsters y weapon) se quedan como están.
    """
    DATABASE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        _move_rank_to_characters(conn)
        _add_activity(conn)
        _add_solo(conn)
        _add_hunt_column(conn, "extra_monsters", "TEXT NOT NULL DEFAULT '[]'")
        _add_hunt_column(conn, "weapon", "TEXT")
        _add_monster_count(conn)
        conn.executescript(SCHEMA)


def _add_solo(conn: sqlite3.Connection) -> None:
    """Migra las cazas que guardaban cuántas personas eran: 1 es en solitario."""
    hunt_columns = {row["name"] for row in conn.execute("PRAGMA table_info(hunts)")}
    if not hunt_columns or "solo" in hunt_columns:
        return

    conn.execute("BEGIN")
    conn.execute("ALTER TABLE hunts ADD COLUMN solo INTEGER NOT NULL DEFAULT 0")
    conn.execute("UPDATE hunts SET solo = 1 WHERE players = 1")  # solo rellena la columna nueva
    conn.commit()


def _add_monster_count(conn: sqlite3.Connection) -> None:
    """Migra las cazas que guardaban los nombres de los monstruos: se queda cuántos eran.

    Las de varios objetivos sin nombres, de la versión 1.0, cuentan como dos.
    """
    hunt_columns = {row["name"] for row in conn.execute("PRAGMA table_info(hunts)")}
    if not hunt_columns or "monster_count" in hunt_columns:
        return

    conn.execute("BEGIN")
    conn.execute("ALTER TABLE hunts ADD COLUMN monster_count INTEGER NOT NULL DEFAULT 1")
    conn.execute(
        "UPDATE hunts SET monster_count ="
        " MAX(1 + json_array_length(extra_monsters), CASE WHEN multiple_targets THEN 2 ELSE 1 END)"
    )
    conn.commit()


def _add_hunt_column(conn: sqlite3.Connection, name: str, definition: str) -> None:
    """Migra las cazas anteriores a una columna nueva, como los otros monstruos o el arma."""
    hunt_columns = {row["name"] for row in conn.execute("PRAGMA table_info(hunts)")}
    if hunt_columns and name not in hunt_columns:
        conn.execute(f"ALTER TABLE hunts ADD COLUMN {name} {definition}")


def _add_activity(conn: sqlite3.Connection) -> None:
    """Migra las bases anteriores al RC y al RM."""
    user_columns = {row["name"] for row in conn.execute("PRAGMA table_info(users)")}
    if user_columns and "activity" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN activity INTEGER NOT NULL DEFAULT 0")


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
