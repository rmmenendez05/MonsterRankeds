import unicodedata
import uuid
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from models.character import Character
from models.hunt import EXCLUDED_QUESTS, Hunt, HuntReport, HuntTypes
from models.user import MonsterHunterGames, SubRanks, User
from repository.hunt_repository import HuntRepository
from repository.user_repository import UserRepository
from services.activity import HUNT_ACTIVITY
from services.ranking import (
    Score,
    apply_points,
    calculate_score,
    counts_for_rank,
    get_top_rank,
)
from services.user_service import AccountNotFoundError


class CharacterNotFoundError(Exception):
    """El usuario no ha vinculado un personaje de ese juego con /link."""


class QuestRankNotAvailableError(Exception):
    """Ese juego no tiene misiones de ese rango."""


class ExcludedQuestError(Exception):
    """La misión no vale para el sistema de rangos."""


class RiseArchicurtidoError(Exception):
    """En Rise solo hay archicurtidos (Risen, Amatsu y Primordial Malzeno) en rango maestro."""


class LowRankArchicurtidoError(Exception):
    """No existen archicurtidos de rango bajo."""


# Wilds tendrá rango maestro con la expansión Ascendance, prevista para 2027.
# Cuando salga, hay que quitarlo de aquí y de TOP_RANKS, en ranking.py.
UNAVAILABLE_QUEST_RANKS = {(MonsterHunterGames.MH_WILDS, SubRanks.RANGO_MAESTRO)}


@dataclass
class HuntResult:
    report: HuntReport
    user: User
    before: Character
    after: Character
    score: Score
    counts: bool  # falso si el rango del jugador exige misiones de rango maestro

    @property
    def points(self) -> int:
        return self.score.total if self.counts else 0


class HuntService:
    """Lo que hace el comando de cazas, sin depender de Discord."""

    def __init__(self, users: UserRepository, hunts: HuntRepository):
        self.users = users
        self.hunts = hunts

    def report_hunt(
        self, discord_id: int, report: HuntReport, quest_name: str | None = None
    ) -> HuntResult:
        """Calcula los puntos de la caza y actualiza el rango del personaje."""
        if quest_name and _simplify(quest_name) in {_simplify(q) for q in EXCLUDED_QUESTS}:
            raise ExcludedQuestError
        self._check_rules(report)

        user = self.users.get_by_discord_id(discord_id)
        if user is None:
            raise AccountNotFoundError
        before = next(
            (c for c in self.users.get_characters(user) if c.game == report.game), None
        )
        if before is None:
            raise CharacterNotFoundError

        score = calculate_score(report)
        counts = counts_for_rank(before.rank, report.quest_rank)
        result = HuntResult(report, user, before, before, score, counts)
        rank, subrank, exp = apply_points(
            before.rank, before.subrank, before.rank_exp, result.points, get_top_rank(report.game)
        )
        result.after = replace(before, rank=rank, subrank=subrank, rank_exp=exp)
        hunt = Hunt(
            id=uuid.uuid4(),
            user_id=user.id,
            report=report,
            points=result.points,
            created_at=datetime.now(UTC),
        )
        self.hunts.save(hunt, result.after)
        self.users.add_activity(discord_id, HUNT_ACTIVITY)
        result.user = replace(user, activity=user.activity + HUNT_ACTIVITY)
        return result

    @staticmethod
    def _check_rules(report: HuntReport) -> None:
        """Rechaza combinaciones que no existen en los juegos.

        En Rise los curtidos son los afligidos (rango maestro) y los Apex (rango alto), así
        que valen los dos rangos.
        """
        if (report.game, report.quest_rank) in UNAVAILABLE_QUEST_RANKS:
            raise QuestRankNotAvailableError
        if report.hunt_type is not HuntTypes.ARCHICURTIDO:
            return
        if report.quest_rank is SubRanks.RANGO_BAJO:
            raise LowRankArchicurtidoError
        if report.game is MonsterHunterGames.MH_RISE and report.quest_rank is not SubRanks.RANGO_MAESTRO:
            raise RiseArchicurtidoError

    def get_history(self, discord_id: int, game: MonsterHunterGames | None = None) -> list[Hunt]:
        """Cazas del usuario, de la más reciente a la más antigua."""
        user = self.users.get_by_discord_id(discord_id)
        if user is None:
            raise AccountNotFoundError
        return self.hunts.get_by_user(user.id, game)


def _simplify(name: str) -> str:
    """Quita tildes, espacios, signos y mayúsculas, para comparar nombres de misiones."""
    decomposed = unicodedata.normalize("NFD", name.lower())
    return "".join(char for char in decomposed if char.isalnum())
