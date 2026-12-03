"""
Форматирование сообщений, профилей и игровых данных Spy Bot.
"""

from html import escape
from typing import Any


def safe_html(value: Any) -> str:
    """Безопасно экранирует пользовательский текст для HTML."""
    return escape(str(value or ""), quote=True)


def format_number(value: int | float) -> str:
    """Разделяет большие числа пробелами."""
    return f"{value:,}".replace(",", " ")


def format_spins(amount: int | float) -> str:
    return f"🪙 {format_number(amount)} шпинов"


def format_experience(amount: int | float) -> str:
    return f"✨ {format_number(amount)} XP"


def format_level(level: int, tier: str) -> str:
    return f"🎖 Уровень {level} · {safe_html(tier)}"


def format_win_rate(wins: int, games: int) -> str:
    if games <= 0:
        return "0%"

    return f"{wins / games * 100:.1f}%"


def format_progress_bar(
    current: int,
    total: int,
    width: int = 10,
) -> str:
    width = max(1, min(int(width), 30))
    total = max(1, int(total))
    current = max(0, min(int(current), total))

    filled = round(current / total * width)
    return "🟩" * filled + "⬜" * (width - filled)


def format_profile(
    nickname: str,
    level: int,
    tier: str,
    games_played: int,
    games_won: int,
    total_xp: int,
) -> str:
    safe_nickname = safe_html(nickname)
    safe_tier = safe_html(tier)

    return (
        f"👤 <b>{safe_nickname}</b>\n"
        f"🎖 Уровень: {level} · {safe_tier}\n"
        f"🎮 Сыграно игр: {format_number(games_played)}\n"
        f"🏆 Побед: {format_number(games_won)}\n"
        f"✨ Опыт: {format_number(total_xp)} XP"
    )


def format_room(
    name: str,
    code: str,
    players_count: int,
    max_players: int,
    status: str,
) -> str:
    statuses = {
        "waiting": "🟢 Ожидает игроков",
        "playing": "🎮 Игра идёт",
        "finished": "🏁 Завершена",
        "closed": "🔒 Закрыта",
    }

    return (
        f"🎮 <b>{safe_html(name)}</b>\n"
        f"🔑 Код: <code>{safe_html(code)}</code>\n"
        f"👥 Игроки: {players_count}/{max_players}\n"
        f"Статус: {statuses.get(status, '❔ Неизвестно')}"
    )


def format_game_result(
    winner: str,
    reason: str,
    players: list[dict[str, Any]],
) -> str:
    safe_winner = safe_html(winner)
    safe_reason = safe_html(reason)

    lines = [
        "🏁 <b>Игра завершена!</b>",
        "",
        f"🏆 Победители: {safe_winner}",
        f"📋 Причина: {safe_reason}",
        "",
        "<b>Участники:</b>",
    ]

    for player in players:
        nickname = safe_html(
            player.get("nickname")
            or player.get("display_name")
            or "Игрок"
        )
        role = safe_html(player.get("role") or "Неизвестно")
        result = "🚫 Выбыл" if player.get("is_eliminated") else "✅ Остался"

        lines.append(f"• {nickname} — {role} — {result}")

    return "\n".join(lines)


def format_ticket_status(status: str) -> str:
    statuses = {
        "new": "🆕 Новое",
        "in_progress": "🛠 В работе",
        "waiting": "⏳ Ожидает ответа",
        "resolved": "✅ Решено",
        "closed": "🔒 Закрыто",
    }

    return statuses.get(status, "❔ Неизвестно")


def format_datetime(value: str | None) -> str:
    if not value:
        return "Не указано"

    return safe_html(value)
