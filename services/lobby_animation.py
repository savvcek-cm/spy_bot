"""Живое оформление лобби: безопасное редактирование одного сообщения.

Telegram не поддерживает произвольную анимацию рамки вокруг текста.
Поэтому рамка анимируется сменой Unicode-кадров через edit_message_text.
Частота ограничена, чтобы не упираться в лимиты Telegram.
"""
from __future__ import annotations

import asyncio
import logging
from html import escape

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from database import games as game_db
from keyboards.group_game import room_actions_keyboard
from services.ui_theme import WAVE_FRAMES, panel, player_name, progress_bar

logger = logging.getLogger(__name__)

_ANIMATION_INTERVAL = 3.2
_ANIMATION_MAX_SECONDS = 15 * 60
_tasks: dict[tuple[int, int], asyncio.Task[None]] = {}


def start_lobby_animation(
    bot: Bot,
    *,
    chat_id: int,
    message_id: int,
    room_id: int,
    viewer_id: int,
) -> None:
    """Запускает или заменяет анимацию конкретного сообщения лобби."""
    key = (chat_id, message_id)
    previous = _tasks.get(key)
    if previous and not previous.done():
        previous.cancel()
    _tasks[key] = asyncio.create_task(
        _animate_lobby(
            bot,
            chat_id=chat_id,
            message_id=message_id,
            room_id=room_id,
            viewer_id=viewer_id,
        ),
        name=f"spy-lobby-{room_id}-{message_id}",
    )


async def _animate_lobby(
    bot: Bot,
    *,
    chat_id: int,
    message_id: int,
    room_id: int,
    viewer_id: int,
) -> None:
    key = (chat_id, message_id)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + _ANIMATION_MAX_SECONDS
    frame = 0

    try:
        while loop.time() < deadline:
            room = await game_db.get_room(room_id)
            if room is None or room.get("status") != "waiting":
                return

            players = await game_db.get_room_players(room_id)
            ready_count = sum(bool(player.get("is_ready")) for player in players)
            total = len(players)
            threshold = max(
                int(room.get("min_players", 3)),
                (total * 70 + 99) // 100,
            )
            is_owner = int(room["owner_id"]) == viewer_id
            is_member = any(
                int(player["user_id"]) == viewer_id for player in players
            )

            lines = [
                f"🔑 Код комнаты: <code>{escape(str(room['room_code']))}</code>",
                f"👥 Игроки: <b>{total}/{int(room['max_players'])}</b>",
                (
                    f"{progress_bar(ready_count, max(total, 1))} "
                    f"<b>{ready_count}/{total} готовы</b>"
                ),
                "",
                "<b>Участники операции:</b>",
            ]
            for player in players:
                nickname = (
                    player.get("nickname")
                    or player.get("display_name")
                    or player.get("username")
                    or f"Игрок {player['user_id']}"
                )
                status = "🟢" if player.get("is_ready") else "◌"
                crown = "  ♛" if int(player["user_id"]) == int(room["owner_id"]) else ""
                lines.append(f"{status} {player_name(str(nickname))}{crown}")

            if is_owner:
                lines.extend(
                    [
                        "",
                        (
                            f"До запуска: <b>{max(0, threshold - ready_count)}</b> "
                            "готовых игроков"
                        ),
                    ]
                )
            elif not is_member:
                lines.extend(["", "Ты просматриваешь комнату, но ещё не вступил."])

            title = str(room.get("title") or "Комната без названия")
            text = panel(title, "\n".join(lines), frame=frame)
            try:
                await bot.edit_message_text(
                    text=text,
                    chat_id=chat_id,
                    message_id=message_id,
                    reply_markup=room_actions_keyboard(
                        room_id=room_id,
                        is_owner=is_owner,
                        is_member=is_member,
                        is_started=False,
                    ),
                    parse_mode="HTML",
                )
            except TelegramBadRequest as exc:
                # Удалённое сообщение/недоступная правка — нет смысла повторять.
                logger.debug("Lobby animation stopped for %s: %s", room_id, exc)
                return
            except TelegramForbiddenError:
                logger.info("Bot cannot edit lobby message in chat %s", chat_id)
                return

            frame = (frame + 1) % len(WAVE_FRAMES)
            await asyncio.sleep(_ANIMATION_INTERVAL)

    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("Lobby animation failed: room_id=%s", room_id)
    finally:
        current = _tasks.get(key)
        if current is asyncio.current_task():
            _tasks.pop(key, None)
