"""Al arrancar, la base de datos existente se pone al día sin perder ni cambiar nada."""

import sqlite3
import uuid
from contextlib import closing

from core import database
from models.hunt import HuntTypes
from repository.hunt_repository import HuntRepository
from services.hunt_service import HuntService
from repository.user_repository import UserRepository

from tests.test_hunt_service import DatabaseTestCase
from tests.test_ranking import make_report

USER = str(uuid.uuid4())

# Esquema de la versión 1.0, la que ya tienen las bases de datos en uso
SCHEMA_V1 = """
CREATE TABLE users (
    id          TEXT PRIMARY KEY,
    discord_id  INTEGER NOT NULL UNIQUE,
    username    TEXT NOT NULL,
    games       TEXT NOT NULL DEFAULT '[]',
    activity    INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE characters (
    user_id     TEXT NOT NULL REFERENCES users(id),
    game        TEXT NOT NULL,
    name        TEXT NOT NULL,
    rank        TEXT NOT NULL,
    subrank     TEXT NOT NULL,
    rank_exp    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, game)
);
CREATE TABLE hunts (
    id                TEXT PRIMARY KEY,
    user_id           TEXT NOT NULL REFERENCES users(id),
    game              TEXT NOT NULL,
    monster           TEXT NOT NULL,
    hunt_type         TEXT NOT NULL,
    quest_rank        TEXT NOT NULL,
    won               INTEGER NOT NULL,
    deaths            INTEGER NOT NULL,
    players           INTEGER,
    duration_seconds  INTEGER,
    nine_stars        INTEGER NOT NULL DEFAULT 0,
    multiple_targets  INTEGER NOT NULL,
    points            INTEGER NOT NULL,
    created_at        TEXT NOT NULL
);
"""

# Cazas de la versión 1.0: en solitario, en grupo y en grupo sin número de personas
HUNTS_V1 = [
    (str(uuid.uuid4()), "Rathian", "CURTIDO", 1, 600, 1, 1, 336),
    (str(uuid.uuid4()), "Diablos", "NORMAL", 4, 300, 0, 0, 40),
    (str(uuid.uuid4()), "Fatalis", "ARCHICURTIDO", None, None, 0, 0, -160),
]


class MigrationTests(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        with closing(sqlite3.connect(self.file)) as conn, conn:
            conn.executescript(SCHEMA_V1)
            conn.execute(
                "INSERT INTO users VALUES (?, 77, 'ana', '[\"MH_WORLD\"]', 45)", (USER,)
            )
            conn.execute(
                "INSERT INTO characters VALUES (?, 'MH_WORLD', 'Ana', 'BOLA_DE_LEFA',"
                " 'RANGO_ALTO', 124)",
                (USER,),
            )
            for hunt_id, monster, hunt_type, players, seconds, nine, multiple, points in HUNTS_V1:
                conn.execute(
                    "INSERT INTO hunts VALUES (?, ?, 'MH_WORLD', ?, ?, 'RANGO_ALTO', ?, 0, ?, ?,"
                    " ?, ?, ?, '2026-12-21T00:00:00+00:00')",
                    (hunt_id, USER, monster, hunt_type, points > 0, players, seconds, nine,
                     multiple, points),
                )
        self.before = self.dump()

    def dump(self) -> dict[str, list[tuple]]:
        """Todo lo guardado en las columnas de la versión 1.0."""
        with closing(sqlite3.connect(self.file)) as conn:
            return {
                table: conn.execute(
                    f"SELECT {', '.join(self.columns(conn, table, original=True))}"
                    f" FROM {table} ORDER BY rowid"
                ).fetchall()
                for table in ("users", "characters", "hunts")
            }

    @staticmethod
    def columns(conn: sqlite3.Connection, table: str, original: bool = False) -> list[str]:
        if original:
            with closing(sqlite3.connect(":memory:")) as empty:
                empty.executescript(SCHEMA_V1)
                return [row[1] for row in empty.execute(f"PRAGMA table_info({table})")]
        return [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]

    def test_existing_content_is_not_changed(self):
        database.init_database()
        self.assertEqual(self.dump(), self.before)

    def test_only_columns_are_added(self):
        database.init_database()
        with closing(sqlite3.connect(self.file)) as conn:
            for table in ("users", "characters", "hunts"):
                with self.subTest(table):
                    old = self.columns(conn, table, original=True)
                    self.assertEqual(self.columns(conn, table)[: len(old)], old)
            added = self.columns(conn, "hunts")[len(self.columns(conn, "hunts", True)):]
        self.assertEqual(sorted(added), ["extra_monsters", "monster_count", "solo", "weapon"])

    def test_old_hunts_are_read_with_the_new_fields(self):
        database.init_database()
        hunts = {h.points: h.report for h in HuntRepository().get_by_user(uuid.UUID(USER))}
        # Con varios objetivos y sin saber cuántos eran, se cuentan dos monstruos
        self.assertEqual(
            {points: (r.solo, r.monsters, r.multiple_targets) for points, r in hunts.items()},
            {336: (True, 2, True), 40: (False, 1, False), -160: (False, 1, False)},
        )

    def test_hunts_with_monster_names_keep_how_many_there_were(self):
        """Entre la 1.0 y esta versión se guardaban los nombres de los otros monstruos."""
        database.init_database()
        with closing(sqlite3.connect(self.file)) as conn, conn:
            conn.execute("ALTER TABLE hunts DROP COLUMN monster_count")
            conn.execute(
                "UPDATE hunts SET extra_monsters = '[\"Diablos\", \"Rathalos\"]'"
                " WHERE monster = 'Rathian'"
            )
        database.init_database()
        monsters = sorted(h.report.monsters for h in HuntRepository().get_by_user(uuid.UUID(USER)))
        self.assertEqual(monsters, [1, 1, 3])

    def test_running_it_again_changes_nothing(self):
        database.init_database()
        with closing(sqlite3.connect(self.file)) as conn:
            first = conn.execute("SELECT * FROM hunts ORDER BY rowid").fetchall()
        database.init_database()
        with closing(sqlite3.connect(self.file)) as conn:
            self.assertEqual(conn.execute("SELECT * FROM hunts ORDER BY rowid").fetchall(), first)

    def test_new_hunts_can_be_saved(self):
        database.init_database()
        service = HuntService(UserRepository(), HuntRepository())
        service.report_hunt(77, make_report(solo=True, monsters=3))
        latest = service.get_history(77)[0]
        self.assertEqual((latest.report.solo, latest.report.monsters), (True, 3))
        self.assertEqual(len(service.get_history(77)), 4)

    def test_nine_stars_difficulty_is_read_as_curtido_without_rewriting_it(self):
        """En bases aún más antiguas, «curtido de 9 estrellas» era una dificultad."""
        with closing(sqlite3.connect(self.file)) as conn, conn:
            conn.execute("UPDATE hunts SET hunt_type = 'CURTIDO_9_ESTRELLAS' WHERE monster = 'Rathian'")
        database.init_database()
        (hunt,) = [h for h in HuntRepository().get_by_user(uuid.UUID(USER)) if h.points == 336]
        self.assertEqual(hunt.report.hunt_type, HuntTypes.CURTIDO)
        with closing(sqlite3.connect(self.file)) as conn:
            stored = conn.execute("SELECT hunt_type FROM hunts WHERE monster = 'Rathian'").fetchone()
        self.assertEqual(stored, ("CURTIDO_9_ESTRELLAS",))
