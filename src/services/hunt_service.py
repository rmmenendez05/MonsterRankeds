import unicodedata
import uuid
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from models.character import Character
from models.hunt import Hunt, HuntReport, HuntTypes
from models.monster import (
    ALWAYS_ARCHICURTIDO,
    ALWAYS_CURTIDO,
    EXCLUDED_QUESTS,
    MONSTERS,
    NEVER_ARCHICURTIDO,
)
from models.user import MonsterHunterGames, SubRanks, User
from repository.hunt_repository import HuntRepository
from repository.user_repository import UserRepository
from services.activity import HUNT_ACTIVITY
from services.hunt_stats import Favorites, get_favorites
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


class UnknownMonsterError(Exception):
    """El monstruo no está en la lista de ese juego."""


class QuestRankNotAvailableError(Exception):
    """Ese juego no tiene misiones de ese rango."""


class AfflictedRankError(Exception):
    """Los afligidos de Rise solo existen en rango maestro."""


class ExcludedQuestError(Exception):
    """La misión no vale para el sistema de rangos."""


class NeverArchicurtidoError(Exception):
    """Ese monstruo solo puede ser normal o curtido."""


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

    def search_monsters(self, game: str | None, text: str) -> list[str]:
        """Monstruos cuyo nombre contiene el texto; primero los que empiezan por él."""
        if game in MONSTERS:
            names = MONSTERS[MonsterHunterGames(game)]
        else:
            names = {name for monsters in MONSTERS.values() for name in monsters}
        text = _simplify(text)
        found = [name for name in names if text in _simplify(name)]
        return sorted(found, key=lambda name: (not _simplify(name).startswith(text), name))

    def report_hunt(
        self, discord_id: int, report: HuntReport, quest_name: str | None = None
    ) -> HuntResult:
        """Calcula los puntos de la caza y actualiza el rango del personaje."""
        if quest_name and _simplify(quest_name) in {_simplify(q) for q in EXCLUDED_QUESTS}:
            raise ExcludedQuestError
        monster, *extras = (_find_monster(report.game, name) for name in report.monsters)
        report = replace(report, monster=monster, extra_monsters=extras)
        if monster in ALWAYS_ARCHICURTIDO:
            report = replace(report, hunt_type=HuntTypes.ARCHICURTIDO)
        elif monster in ALWAYS_CURTIDO:
            report = replace(report, hunt_type=HuntTypes.CURTIDO)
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
        """Rechaza combinaciones que no existen en los juegos."""
        is_curtido = report.hunt_type is HuntTypes.CURTIDO
        is_archicurtido = report.hunt_type is HuntTypes.ARCHICURTIDO
        is_rise = report.game is MonsterHunterGames.MH_RISE

        if (report.game, report.quest_rank) in UNAVAILABLE_QUEST_RANKS:
            raise QuestRankNotAvailableError
        # En Rise solo son archicurtidos los que lo son siempre
        if is_archicurtido and (
            report.monster in NEVER_ARCHICURTIDO
            or (is_rise and report.monster not in ALWAYS_ARCHICURTIDO)
        ):
            raise NeverArchicurtidoError
        if is_archicurtido and report.quest_rank is SubRanks.RANGO_BAJO:
            raise LowRankArchicurtidoError
        # En Rise un curtido es un afligido, salvo los Apex
        if (
            is_rise
            and is_curtido
            and report.monster not in ALWAYS_CURTIDO
            and report.quest_rank is not SubRanks.RANGO_MAESTRO
        ):
            raise AfflictedRankError

    def get_favorites(self, user: User) -> dict[MonsterHunterGames, Favorites]:
        """Monstruo más cazado y arma más usada de cada juego, para la tarjeta."""
        return get_favorites(self.hunts.get_by_user(user.id))

    def get_history(self, discord_id: int, game: MonsterHunterGames | None = None) -> list[Hunt]:
        """Cazas del usuario, de la más reciente a la más antigua."""
        user = self.users.get_by_discord_id(discord_id)
        if user is None:
            raise AccountNotFoundError
        return self.hunts.get_by_user(user.id, game)


def _find_monster(game: MonsterHunterGames, name: str) -> str:
    """Nombre del monstruo tal como está en la lista del juego."""
    found = next((m for m in MONSTERS[game] if _simplify(m) == _simplify(name)), None)
    if found is None:
        raise UnknownMonsterError
    return found


def _simplify(name: str) -> str:
    """Quita tildes, espacios y signos, para que «xenojiiva» encuentre «Xeno'jiiva»."""
    decomposed = unicodedata.normalize("NFD", name.lower())
    return "".join(char for char in decomposed if char.isalnum())
