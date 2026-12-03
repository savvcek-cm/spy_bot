"""
Сервис уведомлений Spy Bot.

Отправляет личные уведомления игрокам,
сообщения о событиях игры и системные оповещения.
"""

import logging
from typing import Iterable

from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
)

logger = logging.getLogger(__name__)


class NotificationServiceError(Exception):
    """Ошибка отправки уведомления."""


class NotificationService:
    def __init__(self, bot: Bot):
        self.bot = bot

    async def send(
        self,
        user_id: int,
        text: str,
        *,
        disable_notification: bool = False,
    ) -> bool:
        """Отправляет личное сообщение пользователю."""
        try:
            await self.bot.send_message(
                chat_id=user_id,
                text=text,
                disable_notification=disable_notification,
            )
            return True

        except TelegramForbiddenError:
            logger.info(
                "Пользователь %s запретил личные сообщения.",
                user_id,
            )
            return False

        except TelegramRetryAfter as exc:
            logger.warning(
                "Telegram ограничил отправку пользователю %s: %s",
                user_id,
                exc,
            )
            return False

        except (TelegramBadRequest, TelegramNetworkError) as exc:
            logger.warning(
                "Не удалось отправить сообщение пользователю %s: %s",
                user_id,
                exc,
            )
            return False

        except Exception:
            logger.exception(
                "Непредвиденная ошибка уведомления пользователя %s.",
                user_id,
            )
            return False

    async def send_many(
        self,
        user_ids: Iterable[int],
        text: str,
        *,
        exclude: Iterable[int] | None = None,
    ) -> dict[str, int]:
        """Рассылает сообщение группе пользователей."""
        excluded = set(exclude or [])
        unique_ids = set(user_ids) - excluded

        sent = 0
        failed = 0

        for user_id in unique_ids:
            if await self.send(user_id, text):
                sent += 1
            else:
                failed += 1

        return {
            "sent": sent,
            "failed": failed,
            "total": len(unique_ids),
        }

    async def notify_game_started(
        self,
        user_ids: Iterable[int],
        room_code: str,
    ) -> dict[str, int]:
        return await self.send_many(
            user_ids,
            (
                "🎮 Игра началась!\n\n"
                f"Комната: <code>{room_code}</code>\n"
                "Твоя роль отправлена отдельным сообщением."
            ),
        )

    async def notify_player_eliminated(
        self,
        user_ids: Iterable[int],
        nickname: str,
    ) -> dict[str, int]:
        return await self.send_many(
            user_ids,
            f"🚫 Игрок <b>{nickname}</b> выбыл из игры.",
        )

    async def notify_game_finished(
        self,
        user_ids: Iterable[int],
        result_text: str,
    ) -> dict[str, int]:
        return await self.send_many(
            user_ids,
            result_text,
        )

    async def notify_room_closed(
        self,
        user_ids: Iterable[int],
        room_code: str,
    ) -> dict[str, int]:
        return await self.send_many(
            user_ids,
            (
                "🔒 Комната закрыта организатором.\n"
                f"Код комнаты: <code>{room_code}</code>"
            ),
        )

    async def notify_personal(
        self,
        user_id: int,
        title: str,
        message: str,
    ) -> bool:
        return await self.send(
            user_id,
            f"<b>{title}</b>\n\n{message}",
        )


notification_service: NotificationService | None = None


def setup_notification_service(bot: Bot) -> NotificationService:
    """Создаёт общий экземпляр сервиса уведомлений."""
    global notification_service
    notification_service = NotificationService(bot)
    return notification_service


def get_notification_service() -> NotificationService:
    if notification_service is None:
        raise NotificationServiceError(
            "Сервис уведомлений ещё не инициализирован."
        )

    return notification_service
