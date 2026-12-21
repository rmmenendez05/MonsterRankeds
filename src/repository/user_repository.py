import json
import sqlite3
import uuid

from core.database import get_connection
from models.character import Character
from models.user import MonsterHunterGames, Ranks, SubRanks, User


class UserRepository:
    """Lee y guarda usuarios en la base de datos."""

    def get_by_discord_id(self, discord_id: int) -> User | None:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE discord_id = ?", (discord_id,)
            ).fetchone()
        return self._to_user(row) if row else None

    def create(self, user: User) -> None:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO users (id, discord_id, username, games) VALUES (?, ?, ?, ?)",
                (
                    str(user.id),
                    user.discord_id,
                    user.username,
                    json.dumps(user.games),
                ),
            )

    def add_activity(self, discord_id: int, points: int) -> None:
        with get_connection() as conn:
            conn.execute(
                "UPDATE users SET activity = activity + ? WHERE discord_id = ?",
                (points, discord_id),
            )

    def get_characters(self, user: User) -> list[Character]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM characters WHERE user_id = ? ORDER BY game",
                (str(user.id),),
            ).fetchall()
        return [self._to_character(row) for row in rows]

    def get_all_characters(
        self, game: MonsterHunterGames | None = None
    ) -> list[tuple[User, Character]]:
        """Personajes de todos los usuarios, de un juego o de todos."""
        query = "SELECT * FROM users JOIN characters ON characters.user_id = users.id"
        values = []
        if game is not None:
            query += " WHERE game = ?"
            values.append(game.value)
        with get_connection() as conn:
            rows = conn.execute(query, values).fetchall()
        return [(self._to_user(row), self._to_character(row)) for row in rows]

    def link_character(self, user: User, character: Character) -> None:
        """Guarda el personaje (o cambia el nombre del de ese juego) y los juegos del usuario."""
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO characters (user_id, game, name, rank, subrank, rank_exp)"
                " VALUES (?, ?, ?, ?, ?, ?)"
                " ON CONFLICT (user_id, game) DO UPDATE SET name = excluded.name",
                (
                    str(character.user_id),
                    character.game.value,
                    character.name,
                    character.rank.value,
                    character.subrank.value,
                    character.rank_exp,
                ),
            )
            conn.execute(
                "UPDATE users SET games = ? WHERE id = ?",
                (json.dumps(user.games), str(user.id)),
            )

    @staticmethod
    def _to_user(row: sqlite3.Row) -> User:
        return User(
            id=uuid.UUID(row["id"]),
            discord_id=row["discord_id"],
            username=row["username"],
            games=[MonsterHunterGames(game) for game in json.loads(row["games"])],
            activity=row["activity"],
        )

    @staticmethod
    def _to_character(row: sqlite3.Row) -> Character:
        return Character(
            user_id=uuid.UUID(row["user_id"]),
            game=MonsterHunterGames(row["game"]),
            name=row["name"],
            rank=Ranks(row["rank"]),
            subrank=SubRanks(row["subrank"]),
            rank_exp=row["rank_exp"],
        )
