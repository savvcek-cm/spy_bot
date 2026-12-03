"""
Защита владельца Spy Bot.

OWNER — единственный пользователь с полными
правами. Другие сотрудники не могут получить
или изменить его привилегии.
"""

from __future__ import annotations

from config import OWNER_ID


class OwnerError(Exception):
    """Ошибка проверки полномочий владельца."""


def is_owner(user_id: int | str | None) -> bool:
    """Проверяет, является ли пользователь владельцем."""

    if user_id is None:
        return False

    try:
        return int(user_id) == int(OWNER_ID)
    except (TypeError, ValueError):
        return False


def require_owner(user_id: int | str | None) -> None:
    """Запрещает выполнение действия не владельцу."""

    if not is_owner(user_id):
        raise OwnerError(
            "Это действие доступно только владельцу бота."
        )


def protect_owner_target(
    actor_id: int | str | None,
    target_id: int | str | None,
) -> None:
    """
    Защищает владельца от изменения другими сотрудниками.

    Сам владелец может управлять обычными целями,
    но не может случайно изменить собственную
    защищённую роль через обычные операции.
    """

    if target_id is None:
        raise OwnerError("Не указан пользователь.")

    if is_owner(target_id):
        raise OwnerError(
            "Нельзя изменять защищённую учётную запись владельца."
        )

    if not is_owner(actor_id):
        raise OwnerError(
            "Управлять персоналом может только владелец."
        )
