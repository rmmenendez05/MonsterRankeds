import uuid

from models.character import Character
from models.user import MonsterHunterGames, Ranks, SubRanks, User
from repository.user_repository import UserRepository
from services.ranking import progress_key, total_points


class AccountNotFoundError(Exception):
    """El usuario todavía no ha creado su cuenta con /login."""


class AccountAlreadyExistsError(Exception):
    """El usuario ya tiene una cuenta."""


class UserService:
    """Lo que hacen los comandos de usuario, sin depender de Discord."""

    def __init__(self, repository: UserRepository):
        self.repository = repository

    def login(self, discord_id: int, username: str) -> User:
        """Crea la cuenta. Falla si el usuario ya tiene una."""
        if self.repository.get_by_discord_id(discord_id):
            raise AccountAlreadyExistsError

        user = User(
            id=uuid.uuid4(),
            discord_id=discord_id,
            username=username,
            games=[],
        )
        self.repository.create(user)
        return user

    def get_profile(self, discord_id: int) -> tuple[User, list[Character]]:
        """Devuelve la cuenta y sus personajes vinculados."""
        user = self.repository.get_by_discord_id(discord_id)
        if user is None:
            raise AccountNotFoundError
        return user, self.repository.get_characters(user)

    def get_ranking(self, game: MonsterHunterGames) -> list[tuple[User, Character]]:
        """Jugadores de un juego, del rango más alto al más bajo."""
        return sorted(
            self.repository.get_all_characters(game),
            key=lambda entry: progress_key(entry[1].rank, entry[1].subrank, entry[1].rank_exp),
            reverse=True,
        )

    def get_global_ranking(self) -> list[tuple[User, list[Character]]]:
        """Jugadores con sus personajes, ordenados por la suma de puntos de todos los juegos."""
        players: dict[int, tuple[User, list[Character]]] = {}
        for user, character in self.repository.get_all_characters():
            players.setdefault(user.discord_id, (user, []))[1].append(character)
        return sorted(
            players.values(),
            key=lambda entry: sum(total_points(c.rank, c.subrank, c.rank_exp) for c in entry[1]),
            reverse=True,
        )

    def link(
        self, discord_id: int, game: MonsterHunterGames, name: str
    ) -> tuple[User, Character]:
        """Verifica la cuenta y le vincula el personaje de ese juego.

        Si ya había uno, solo cambia el nombre: el rango y la experiencia se conservan.
        """
        user = self.repository.get_by_discord_id(discord_id)
        if user is None:
            raise AccountNotFoundError

        characters = {c.game: c for c in self.repository.get_characters(user)}
        character = characters.get(game)
        if character:
            character.name = name
        else:
            character = Character(
                user_id=user.id,
                game=game,
                name=name,
                rank=Ranks.PAPEL_CON_DIARREA,
                subrank=SubRanks.RANGO_BAJO,
                rank_exp=0,
            )
        if game not in user.games:
            user.games.append(game)
        self.repository.link_character(user, character)
        return user, character
