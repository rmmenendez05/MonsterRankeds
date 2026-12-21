"""RC (rango de cazador) y RM (rango maestro): suben con la actividad en el servidor."""

import time
from collections.abc import Callable

from repository.user_repository import UserRepository

MESSAGE_ACTIVITY = 1
HUNT_ACTIVITY = 5
# Los mensajes solo cuentan una vez en este tiempo, para que no sirva hacer spam
MESSAGE_COOLDOWN_SECONDS = 60

ACTIVITY_PER_RC = 20
RC_PER_RM = 10


def get_rc(activity: int) -> int:
    """Se empieza en RC 1."""
    return 1 + activity // ACTIVITY_PER_RC


def get_rm(activity: int) -> int:
    """Uno por cada 10 RC."""
    return get_rc(activity) // RC_PER_RM


class ActivityService:
    def __init__(self, users: UserRepository, clock: Callable[[], float] = time.monotonic):
        self.users = users
        self.clock = clock
        self._last_message: dict[int, float] = {}

    def record_message(self, discord_id: int) -> None:
        """Suma actividad por escribir. Si la persona no tiene cuenta, no hace nada."""
        now = self.clock()
        last = self._last_message.get(discord_id)
        if last is not None and now - last < MESSAGE_COOLDOWN_SECONDS:
            return
        self._last_message[discord_id] = now
        self.users.add_activity(discord_id, MESSAGE_ACTIVITY)
