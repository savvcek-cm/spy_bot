"""
Статистика игроков Spy Bot.

Отвечает за:
- получение статистики;
- фиксацию завершённых игр;
- подсчёт побед и поражений;
- начисление опыта;
- определение уровня игрока.
"""

from dataclasses import dataclass
from typing import Any

from database.connection import get_connection


@dataclass
class PlayerStatistics:
    user_id: int
    games_played: int = 0
    games_won: int = 0
    games_lost: int = 0
    spy_games: int = 0
    spy_wins: int = 0
    civilian_games: int = 0
    civilian_wins: int = 0
    total_xp: int = 0
    level: int = 1

    @property
    def win_rate(self) -> float:
        if self.games_played == 0:
            return 0.0
        return round(self.games_won / self.games_played * 100, 1)

    @property
    def spy_win_rate(self) -> float:
        if self.spy_games == 0:
            return 0.0
        return round(self.spy_wins / self.spy_games * 100, 1)

    @property
    def civilian_win_rate(self) -> float:
        if self.civilian_games == 0:
            return 0.0
        return round(self.civilian_wins / self.civilian_games * 100, 1)


def xp_for_level(level: int) -> int:
    """Опыт, необходимый для достижения следующего уровня."""
    if level >= 100:
        return 0
    return 100 + (level - 1) * 25


def calculate_level(total_xp: int) -> tuple[int, int]:
    """Возвращает текущий уровень и опыт внутри уровня."""
    xp = max(0, int(total_xp))
    level = 1

    while level < 100:
        required = xp_for_level(level)
        if xp < required:
            break
        xp -= required
        level += 1

    if level >= 100:
        return 100, 0

    return level, xp


def get_tier(level: int) -> str:
    """Возвращает игровой ранг."""
    if level <= 5:
        return "Новичок"
    if level <= 15:
        return "Стажёр"
    if level <= 30:
        return "Агент"
    if level <= 50:
        return "Профессионал"
    if level <= 80:
        return "Элитный агент"
    if level <= 95:
        return "Мастер шпионажа"
    return "Легенда"


def _row_to_statistics(row: Any, user_id: int) -> PlayerStatistics:
    if row is None:
        return PlayerStatistics(user_id=user_id)

    keys = set(row.keys())

    def value(name: str, default: int = 0) -> int:
        return int(row[name] or 0) if name in keys else default

    total_xp = value("total_xp")
    calculated_level, _ = calculate_level(total_xp)

    return PlayerStatistics(
        user_id=user_id,
        games_played=value("games_played"),
        games_won=value("games_won"),
        games_lost=value("games_lost"),
        spy_games=value("spy_games"),
        spy_wins=value("spy_wins"),
        civilian_games=value("civilian_games"),
        civilian_wins=value("civilian_wins"),
        total_xp=total_xp,
        level=value("level", calculated_level),
    )


async def get_statistics(user_id: int) -> PlayerStatistics:
    """Получает статистику игрока."""
    db = await get_connection()

    cursor = await db.execute(
        "SELECT * FROM user_stats WHERE user_id = ?",
        (user_id,),
    )
    row = await cursor.fetchone()

    return _row_to_statistics(row, user_id)


async def get_leaderboard(limit: int = 10) -> list[PlayerStatistics]:
    """Возвращает рейтинг игроков по опыту."""
    limit = max(1, min(int(limit), 100))
    db = await get_connection()

    cursor = await db.execute(
        """
        SELECT *
        FROM user_stats
        ORDER BY total_xp DESC, games_won DESC
        LIMIT ?
        """,
        (limit,),
    )
    rows = await cursor.fetchall()

    return [
        _row_to_statistics(row, int(row["user_id"]))
        for row in rows
    ]


async def get_top_winners(limit: int = 10) -> list[PlayerStatistics]:
    """Возвращает рейтинг по количеству побед."""
    limit = max(1, min(int(limit), 100))
    db = await get_connection()

    cursor = await db.execute(
        """
        SELECT *
        FROM user_stats
        ORDER BY games_won DESC, total_xp DESC
        LIMIT ?
        """,
        (limit,),
    )
    rows = await cursor.fetchall()

    return [
        _row_to_statistics(row, int(row["user_id"]))
        for row in rows
    ]


async def add_experience(
    user_id: int,
    amount: int,
) -> PlayerStatistics:
    """Начисляет опыт и обновляет уровень."""
    if amount <= 0:
        raise ValueError("Количество опыта должно быть положительным.")

    db = await get_connection()

    async with db.execute("BEGIN IMMEDIATE"):
        cursor = await db.execute(
            "SELECT total_xp FROM user_stats WHERE user_id = ?",
            (user_id,),
        )
        row = await cursor.fetchone()

        if row is None:
            await db.execute(
                """
                INSERT INTO user_stats (user_id, total_xp)
                VALUES (?, ?)
                """,
                (user_id, amount),
            )
            total_xp = amount
        else:
            total_xp = int(row["total_xp"] or 0) + amount
            await db.execute(
                """
                UPDATE user_stats
                SET total_xp = ?
                WHERE user_id = ?
                """,
                (total_xp, user_id),
            )

        level, _ = calculate_level(total_xp)

        await db.execute(
            """
            UPDATE user_stats
            SET level = ?
            WHERE user_id = ?
            """,
            (level, user_id),
        )

    return await get_statistics(user_id)


async def get_level_progress(user_id: int) -> dict[str, Any]:
    """Возвращает информацию о прогрессе уровня."""
    stats = await get_statistics(user_id)
    level, current_xp = calculate_level(stats.total_xp)

    required_xp = xp_for_level(level)
    progress = (
        100.0
        if level >= 100
        else round(current_xp / required_xp * 100, 1)
    )

    return {
        "level": level,
        "tier": get_tier(level),
        "total_xp": stats.total_xp,
        "current_xp": current_xp,
        "required_xp": required_xp,
        "progress": progress,
        "is_max_level": level >= 100,
    }


async def get_statistics_summary(user_id: int) -> dict[str, Any]:
    """Формирует сводку для профиля игрока."""
    stats = await get_statistics(user_id)
    level_info = await get_level_progress(user_id)

    return {
        "user_id": user_id,
        "games_played": stats.games_played,
        "games_won": stats.games_won,
        "games_lost": stats.games_lost,
        "win_rate": stats.win_rate,
        "spy_games": stats.spy_games,
        "spy_wins": stats.spy_wins,
        "spy_win_rate": stats.spy_win_rate,
        "civilian_games": stats.civilian_games,
        "civilian_wins": stats.civilian_wins,
        "civilian_win_rate": stats.civilian_win_rate,
        **level_info,
    }
