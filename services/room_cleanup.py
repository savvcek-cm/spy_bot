"""Periodic cleanup for inactive Spy Bot waiting rooms."""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot

from database import games as game_db

logger = logging.getLogger(__name__)

IDLE_MINUTES = 15
CHECK_INTERVAL_SECONDS = 60


async def run_room_cleanup(bot: Bot) -> None:
    """Close lobbies after 15 minutes without joins, leaves or ready changes."""
    while True:
        try:
            room_ids = await game_db.close_idle_rooms(IDLE_MINUTES)
            for room_id in room_ids:
                room = await game_db.get_room(room_id)
                if room is None or not room["chat_id"]:
                    continue
                try:
                    await bot.send_message(
                        chat_id=room["chat_id"],
                        message_thread_id=room["topic_id"],
                        text=(
                            "⌛ <b>Комната автоматически закрыта</b>\n\n"
                            "В лобби не было активности 15 минут. "
                            "Создай новую комнату, чтобы начать игру."
                        ),
                        parse_mode="HTML",
                    )
                except Exception:
                    logger.warning(
                        "Could not notify chat about idle room closure: room_id=%s",
                        room_id,
                        exc_info=True,
                    )
            if room_ids:
                logger.info("Closed %s idle waiting rooms", len(room_ids))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Idle room cleanup iteration failed")

        await asyncio.sleep(CHECK_INTERVAL_SECONDS)
