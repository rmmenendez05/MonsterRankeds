import sqlite3
import uuid
from datetime import datetime

from core.database import get_connection
from models.character import Character
from models.hunt import Hunt, HuntReport, HuntTypes
from models.user import MonsterHunterGames, SubRanks


class HuntRepository:
    """Guarda las cazas en la base de datos."""

    def save(self, hunt: Hunt, character: Character) -> None:
        """Guarda la caza y el nuevo rango del personaje a la vez."""
        report = hunt.report
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO hunts (id, user_id, game, monster, hunt_type, quest_rank, won,"
                " deaths, players, duration_seconds, nine_stars, multiple_targets, points,"
                " created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    str(hunt.id),
                    str(hunt.user_id),
                    report.game.value,
                    report.monster,
                    report.hunt_type.value,
                    report.quest_rank.value,
                    report.won,
                    report.deaths,
                    report.players,
                    report.duration_seconds,
                    report.nine_stars,
                    report.multiple_targets,
                    hunt.points,
                    hunt.created_at.isoformat(),
                ),
            )
            conn.execute(
                "UPDATE characters SET rank = ?, subrank = ?, rank_exp = ?"
                " WHERE user_id = ? AND game = ?",
                (
                    character.rank.value,
                    character.subrank.value,
                    character.rank_exp,
                    str(character.user_id),
                    character.game.value,
                ),
            )

    def get_by_user(self, user_id: uuid.UUID, game: MonsterHunterGames | None = None) -> list[Hunt]:
        """Cazas de un usuario, de la más reciente a la más antigua."""
        query = "SELECT * FROM hunts WHERE user_id = ?"
        values = [str(user_id)]
        if game is not None:
            query += " AND game = ?"
            values.append(game.value)
        with get_connection() as conn:
            rows = conn.execute(query + " ORDER BY created_at DESC", values).fetchall()
        return [self._to_hunt(row) for row in rows]

    @staticmethod
    def _to_hunt(row: sqlite3.Row) -> Hunt:
        return Hunt(
            id=uuid.UUID(row["id"]),
            user_id=uuid.UUID(row["user_id"]),
            report=HuntReport(
                game=MonsterHunterGames(row["game"]),
                monster=row["monster"],
                hunt_type=HuntTypes(row["hunt_type"]),
                quest_rank=SubRanks(row["quest_rank"]),
                won=bool(row["won"]),
                deaths=row["deaths"],
                players=row["players"],
                duration_seconds=row["duration_seconds"],
                nine_stars=bool(row["nine_stars"]),
                multiple_targets=bool(row["multiple_targets"]),
            ),
            points=row["points"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )
