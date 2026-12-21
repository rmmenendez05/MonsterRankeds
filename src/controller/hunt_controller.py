import logging
import re

import discord
from discord import app_commands

from controller.options import GameOption
from controller.responses import send_account_not_found, send_card
from models.hunt import Hunt, HuntReport, HuntTypes
from models.user import MonsterHunterGames, SubRanks
from services.hunt_service import (
    AfflictedRankError,
    CharacterNotFoundError,
    ExcludedQuestError,
    HuntResult,
    HuntService,
    LowRankArchicurtidoError,
    NeverArchicurtidoError,
    NineStarsNotAvailableError,
    QuestRankNotAvailableError,
    UnknownMonsterError,
)
from services.hunt_stats import HuntStats, calculate_stats
from services.display_names import GAME_NAMES, format_name, rank_name
from services.user_service import AccountNotFoundError

log = logging.getLogger(__name__)

MAX_AUTOCOMPLETE = 25  # límite de Discord
HISTORY_LENGTH = 10

# Aviso para cada caza rechazada. No se guarda ninguna
ERROR_MESSAGES = {
    ExcludedQuestError: "Esa misión no vale para el ranked, así que no se ha registrado.",
    UnknownMonsterError: "Ese monstruo no está en {game}. Elígelo de la lista.",
    QuestRankNotAvailableError: "{game} todavía no tiene {rank}.",
    NineStarsNotAvailableError: "Las 9 o 10 estrellas solo valen para curtidos de World y Wilds.",
    AfflictedRankError: "En Rise, curtido significa afligido, y solo los hay en rango maestro.",
    NeverArchicurtidoError: "Ese monstruo no puede ser archicurtido. Elige normal o curtido.",
    LowRankArchicurtidoError: "No hay archicurtidos de rango bajo. Elige rango alto o maestro.",
    CharacterNotFoundError: "No tienes personaje en {game}. Usa `/link` para vincularlo.",
}


class DurationTransformer(app_commands.Transformer):
    """Convierte «12:34» en segundos."""

    async def transform(self, interaction: discord.Interaction, value: str) -> int:
        match = re.fullmatch(r"(\d{1,2}):([0-5]\d)", value.strip())
        seconds = int(match[1]) * 60 + int(match[2]) if match else 0
        if not 0 < seconds <= 60 * 60:
            raise app_commands.TransformerError(value, self.type, self)
        return seconds


class HuntController:
    """Recibe las cazas que envían los jugadores y responde con los puntos."""

    def __init__(self, service: HuntService):
        self.service = service

    def register(self, tree: app_commands.CommandTree) -> None:
        @tree.command(name="hunt", description="Registra una caza y actualiza tu rango")
        @app_commands.describe(
            juego="Juego en el que has cazado",
            monstruo="Escribe parte del nombre y elígelo de la lista",
            dificultad="Dificultad de la misión. En Rise, los afligidos son curtidos",
            rango="Rango de la misión",
            victoria="¿Habéis completado la misión?",
            desmayos="Tus desmayos, sin contar los del resto del grupo",
            tiempo="Tiempo total en minutos y segundos, por ejemplo 12:34",
            personas="Cuántos jugadores erais (1 si ibas en solitario)",
            nueve_o_diez_estrellas="¿Era una misión curtida de 9 o 10 estrellas? (no por defecto)",
            varios_objetivos="¿La misión tenía varios objetivos? (no por defecto)",
            mision="Nombre de la misión. Algunas de evento no valen",
        )
        async def hunt(
            interaction: discord.Interaction,
            juego: GameOption,
            monstruo: app_commands.Range[str, 1, 100],
            dificultad: HuntTypes,
            rango: SubRanks,
            victoria: bool,
            desmayos: app_commands.Range[int, 0, 5],
            tiempo: app_commands.Transform[int, DurationTransformer],
            personas: app_commands.Range[int, 1, 4],
            nueve_o_diez_estrellas: bool = False,
            varios_objetivos: bool = False,
            mision: app_commands.Range[str, 1, 100] | None = None,
        ) -> None:
            report = HuntReport(
                game=juego,
                monster=monstruo,
                hunt_type=dificultad,
                quest_rank=rango,
                won=victoria,
                deaths=desmayos,
                players=personas,
                duration_seconds=tiempo,
                nine_stars=nueve_o_diez_estrellas,
                multiple_targets=varios_objetivos,
            )
            await self.hunt(interaction, report, mision)

        @hunt.autocomplete("monstruo")
        async def search_monster(
            interaction: discord.Interaction, current: str
        ) -> list[app_commands.Choice[str]]:
            names = self.service.search_monsters(interaction.namespace.juego, current)
            return [app_commands.Choice(name=n, value=n) for n in names[:MAX_AUTOCOMPLETE]]

        @hunt.error
        async def hunt_error(
            interaction: discord.Interaction, error: app_commands.AppCommandError
        ) -> None:
            if isinstance(error, app_commands.TransformerError):
                await interaction.response.send_message(
                    "Escribe el tiempo como minutos:segundos, por ejemplo `12:34` (máximo 60:00).",
                    ephemeral=True,
                )
            else:
                log.error("Error en /hunt", exc_info=error)

        @tree.command(name="history", description="Muestra tus últimas cazas y sus puntos")
        @app_commands.describe(juego="Déjalo vacío para ver todos los juegos")
        async def history(
            interaction: discord.Interaction, juego: GameOption | None = None
        ) -> None:
            await self.history(interaction, juego)

        @tree.command(name="stats", description="Muestra tus estadísticas de caza")
        @app_commands.describe(juego="Déjalo vacío para sumar todos los juegos")
        async def stats(
            interaction: discord.Interaction, juego: GameOption | None = None
        ) -> None:
            await self.stats(interaction, juego)

    async def hunt(
        self, interaction: discord.Interaction, report: HuntReport, quest_name: str | None
    ) -> None:
        try:
            result = self.service.report_hunt(interaction.user.id, report, quest_name)
        except AccountNotFoundError:
            await send_account_not_found(interaction)
            return
        except tuple(ERROR_MESSAGES) as error:
            message = ERROR_MESSAGES[type(error)].format(
                game=GAME_NAMES[report.game], rank=format_name(report.quest_rank).lower()
            )
            await interaction.response.send_message(message, ephemeral=True)
            return

        await send_card(
            interaction, result.user, [result.after], self._build_message(result)
        )

    async def history(
        self, interaction: discord.Interaction, game: MonsterHunterGames | None
    ) -> None:
        hunts = await self._get_hunts(interaction, game)
        if not hunts:
            return
        embed = discord.Embed(
            title="Tus últimas cazas",
            description="\n".join(self._build_history_line(h) for h in hunts[:HISTORY_LENGTH]),
            color=discord.Color.gold(),
        )
        embed.set_footer(text=f"{min(len(hunts), HISTORY_LENGTH)} de {len(hunts)} cazas")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def stats(
        self, interaction: discord.Interaction, game: MonsterHunterGames | None
    ) -> None:
        hunts = await self._get_hunts(interaction, game)
        stats = calculate_stats(hunts)
        if stats is None:
            return
        await interaction.response.send_message(
            embed=self._build_stats_embed(stats, game), ephemeral=True
        )

    async def _get_hunts(
        self, interaction: discord.Interaction, game: MonsterHunterGames | None
    ) -> list[Hunt]:
        """Devuelve las cazas. Si no hay ninguna, ya deja respondida la petición."""
        try:
            hunts = self.service.get_history(interaction.user.id, game)
        except AccountNotFoundError:
            await send_account_not_found(interaction)
            return []
        if not hunts:
            await interaction.response.send_message(
                "Todavía no hay cazas. Usa `/hunt` para registrar una.", ephemeral=True
            )
        return hunts

    @staticmethod
    def _build_history_line(hunt: Hunt) -> str:
        report = hunt.report
        # Discord muestra la fecha en la zona horaria de cada usuario
        date = discord.utils.format_dt(hunt.created_at, "d")
        result = "victoria" if report.won else "derrota"
        difficulty = format_name(report.hunt_type).lower()
        return f"{date} **{report.monster}** ({difficulty}), {result}: **{hunt.points:+d}**"

    @staticmethod
    def _build_stats_embed(stats: HuntStats, game: MonsterHunterGames | None) -> discord.Embed:
        embed = discord.Embed(
            title="Tus estadísticas",
            description=GAME_NAMES[game] if game else "Todos los juegos",
            color=discord.Color.gold(),
        )
        hours, minutes = divmod(stats.seconds // 60, 60)
        embed.add_field(name="Cazas", value=str(stats.hunts))
        embed.add_field(name="Victorias", value=f"{stats.wins} ({stats.win_rate:.0%})")
        embed.add_field(name="Desmayos", value=str(stats.deaths))
        embed.add_field(name="Puntos totales", value=f"{stats.points:+d}")
        embed.add_field(name="Media por caza", value=_format_number(stats.points / stats.hunts))
        embed.add_field(name="Mejor caza", value=f"{stats.best:+d}")
        embed.add_field(name="Tiempo jugado", value=f"{hours} h {minutes} min")
        if stats.points_per_minute is not None:
            embed.add_field(name="Puntos por minuto", value=_format_number(stats.points_per_minute))
        embed.add_field(name="Monstruo más cazado", value=stats.favorite_monster)
        return embed

    @staticmethod
    def _build_message(result: HuntResult) -> str:
        report = result.report
        score = result.score
        minutes, seconds = divmod(report.duration_seconds, 60)
        people = "en solitario" if report.solo else f"{report.players} personas"
        faints = "1 desmayo" if report.deaths == 1 else f"{report.deaths} desmayos"
        difficulty = format_name(report.hunt_type).lower()
        lines = [
            f"**{report.monster}** ({difficulty}): {'victoria' if report.won else 'derrota'}",
            f"{GAME_NAMES[report.game]}, {format_name(report.quest_rank).lower()}",
            f"{minutes}:{seconds:02d}, {people}, {faints}",
        ]
        if not result.counts:
            lines.append(
                f"**Total: 0 puntos.** En {rank_name(result.before.rank)} solo cuentan las"
                " misiones de rango maestro, para subir y para bajar."
            )
            return "\n".join(lines)
        if report.won:
            multiplier = f"{score.multiplier / 100:g}".replace(".", ",")
            lines.append(f"Caza: {score.base} × {multiplier} = +{score.earned}")
            if score.lost:
                lines.append(f"Penalización por desmayos: -{score.lost}")
        lines.append(f"**Total: {score.total:+d} puntos**")

        before = (result.before.rank, result.before.subrank)
        after = (result.after.rank, result.after.subrank)
        if after != before:
            verb = "Subes" if score.total > 0 else "Bajas"
            lines.append(f"{verb} a **{rank_name(after[0])}, {format_name(after[1]).lower()}**")
        return "\n".join(lines)


def _format_number(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")
