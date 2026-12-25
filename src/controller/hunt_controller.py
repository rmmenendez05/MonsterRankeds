import asyncio
from io import BytesIO

import discord
from discord import app_commands

from controller.options import GameOption, QuestRankOption
from controller.responses import send_account_not_found, send_card
from models.hunt import MAX_MONSTERS, Hunt, HuntReport, HuntTypes
from models.user import MonsterHunterGames, SubRanks
from services.hunt_service import (
    CharacterNotFoundError,
    ExcludedQuestError,
    HuntResult,
    HuntService,
    LowRankArchicurtidoError,
    QuestRankNotAvailableError,
    RiseArchicurtidoError,
)
from services.history_card import render_history_card
from services.hunt_stats import HuntStats, calculate_stats
from services.display_names import GAME_NAMES, format_name, monsters_text, rank_name
from services.ranking import LOW_RANK_DIVISOR, get_bonus
from services.user_service import AccountNotFoundError

HISTORY_LENGTH = 10

# Aviso para cada caza rechazada. No se guarda ninguna
ERROR_MESSAGES = {
    ExcludedQuestError: "Esa misión no vale para el ranked, así que no se ha registrado.",
    QuestRankNotAvailableError: "{game} todavía no tiene {rank}.",
    RiseArchicurtidoError: (
        "En Rise solo hay archicurtidos en rango maestro: los Risen, Amatsu y Primordial Malzeno."
    ),
    LowRankArchicurtidoError: "No hay archicurtidos de rango bajo. Elige rango alto o maestro.",
    CharacterNotFoundError: "No tienes personaje en {game}. Usa `/link` para vincularlo.",
}


class HuntController:
    """Recibe las cazas que envían los jugadores y responde con los puntos."""

    def __init__(self, service: HuntService):
        self.service = service

    def register(self, tree: app_commands.CommandTree) -> None:
        @tree.command(name="hunt", description="Registra una caza y actualiza tu rango")
        @app_commands.describe(
            juego="Juego en el que has cazado",
            dificultad="Dificultad de la misión. En Rise, los afligidos y los Apex son curtidos",
            rango="Rango de la misión",
            victoria="¿Habéis completado la misión?",
            desmayos="Tus desmayos, sin contar los del resto del grupo",
            solear="¿Has cazado en solitario? Si lo dejas vacío, en grupo",
            monstruos="Cuántos monstruos tenía la misión. Si lo dejas vacío, 1",
            mision="Nombre de la misión. Algunas de evento no valen",
        )
        async def hunt(
            interaction: discord.Interaction,
            juego: GameOption,
            dificultad: HuntTypes,
            rango: QuestRankOption,
            victoria: bool,
            desmayos: app_commands.Range[int, 0, 5],
            solear: bool = False,
            monstruos: app_commands.Range[int, 1, MAX_MONSTERS] = 1,
            mision: app_commands.Range[str, 1, 100] | None = None,
        ) -> None:
            report = HuntReport(
                game=juego,
                hunt_type=dificultad,
                quest_rank=rango,
                won=victoria,
                deaths=desmayos,
                solo=solear,
                monsters=monstruos,
            )
            await self.hunt(interaction, report, mision)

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

        await send_card(interaction, result.user, [result.after], self._build_message(result))

    async def history(
        self, interaction: discord.Interaction, game: MonsterHunterGames | None
    ) -> None:
        hunts = await self._get_hunts(interaction, game)
        if not hunts:
            return
        shown = hunts[:HISTORY_LENGTH]
        await interaction.response.defer(ephemeral=True)
        image = await asyncio.to_thread(render_history_card, shown, len(hunts), game)
        await interaction.followup.send(
            f"Tus últimas cazas: {len(shown)} de {len(hunts)}",
            file=discord.File(BytesIO(image), filename="historial.png"),
            ephemeral=True,
        )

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
    def _build_stats_embed(stats: HuntStats, game: MonsterHunterGames | None) -> discord.Embed:
        embed = discord.Embed(
            title="Tus estadísticas",
            description=GAME_NAMES[game] if game else "Todos los juegos",
            color=discord.Color.gold(),
        )
        embed.add_field(name="Cazas", value=str(stats.hunts))
        embed.add_field(name="Victorias", value=f"{stats.wins} ({stats.win_rate:.0%})")
        embed.add_field(name="Desmayos", value=str(stats.deaths))
        embed.add_field(name="Puntos totales", value=f"{stats.points:+d}")
        embed.add_field(name="Media por caza", value=_format_number(stats.points / stats.hunts))
        embed.add_field(name="Mejor caza", value=f"{stats.best:+d}")
        return embed

    @staticmethod
    def _build_message(result: HuntResult) -> str:
        report = result.report
        score = result.score
        people = "En solitario" if report.solo else "En grupo"
        faints = "1 desmayo" if report.deaths == 1 else f"{report.deaths} desmayos"
        difficulty = format_name(report.hunt_type).lower()
        lines = [
            f"**{monsters_text(report.monsters)}** ({difficulty}):"
            f" {'victoria' if report.won else 'derrota'}",
            f"{GAME_NAMES[report.game]}, {format_name(report.quest_rank).lower()}",
            f"{people}, {faints}",
        ]
        if not result.counts:
            lines.append(
                f"**Total: 0 puntos.** En {rank_name(result.before.rank)} solo cuentan las"
                " misiones de rango maestro, para subir y para bajar."
            )
            return "\n".join(lines)
        if report.won:
            lines.append(f"Caza: {_format_earned(result)}")
            if score.lost:
                lines.append(f"Penalización por desmayos: -{score.lost}")
        lines.append(f"**Total: {score.total:+d} puntos**")

        before = (result.before.rank, result.before.subrank)
        after = (result.after.rank, result.after.subrank)
        if after != before:
            verb = "Subes" if score.total > 0 else "Bajas"
            lines.append(f"{verb} a **{rank_name(after[0])}, {format_name(after[1]).lower()}**")
        return "\n".join(lines)


def _format_earned(result: HuntResult) -> str:
    """La cuenta de la fórmula: (base + base × bonificaciones) × monstruos, a la mitad en
    rango bajo."""
    report = result.report
    base, earned = result.score.base, result.score.earned
    bonus = get_bonus(report)
    text = f"({base} + {base} × {_format_hundredths(bonus)})" if bonus else str(base)
    if report.quest_rank is SubRanks.RANGO_BAJO:
        text += f" × {_format_hundredths(100 // LOW_RANK_DIVISOR)}"
    if report.monsters > 1:
        text += f" × {report.monsters}"
    if text == str(base):
        return f"+{earned}"
    # Sin nada detrás, el paréntesis sobra: «40 + 40 × 1 = +80»
    if bonus and text.endswith(")"):
        text = text[1:-1]
    return f"{text} = +{earned}"


def _format_hundredths(value: int) -> str:
    return f"{value / 100:g}".replace(".", ",")


def _format_number(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")
