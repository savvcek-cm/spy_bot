from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any


class SecurityError(Exception):
    """Ошибка проверки безопасности."""


@dataclass(frozen=True)
class ActionContext:
    user_id: int
    game_id: int | None = None
    room_id: int | None = None
    expected_phase: str | None = None
    callback_timestamp: int | None = None


CALLBACK_MAX_AGE_SECONDS = 60 * 60 * 3
CALLBACK_DATA_MAX_LENGTH = 64

ALLOWED_GAME_PHASES = {
    "waiting",
    "role_assignment",
    "asking",
    "voting",
    "spy_guess",
    "finished",
    "cancelled",
}


def validate_user_id(user_id: Any) -> int:
    try:
        value = int(user_id)
    except (TypeError, ValueError):
        raise SecurityError("Некорректный ID пользователя.")

    if value <= 0:
        raise SecurityError("Некорректный ID пользователя.")

    return value


def validate_callback_data(callback_data: str) -> str:
    if not isinstance(callback_data, str):
        raise SecurityError("Некорректные данные кнопки.")

    if not callback_data or len(callback_data.encode("utf-8")) > CALLBACK_DATA_MAX_LENGTH:
        raise SecurityError("Данные кнопки недопустимы.")

    if not re.fullmatch(r"[a-zA-Z0-9_:\-\.]+", callback_data):
        raise SecurityError("В кнопке обнаружены недопустимые символы.")

    return callback_data


def validate_game_phase(
    current_phase: str,
    expected_phase: str | None = None,
) -> None:
    if current_phase not in ALLOWED_GAME_PHASES:
        raise SecurityError("Неизвестная фаза игры.")

    if expected_phase and current_phase != expected_phase:
        raise SecurityError("Это действие сейчас недоступно.")


def validate_callback_age(
    callback_timestamp: int | None,
    max_age: int = CALLBACK_MAX_AGE_SECONDS,
) -> None:
    if callback_timestamp is None:
        return

    try:
        timestamp = int(callback_timestamp)
    except (TypeError, ValueError):
        raise SecurityError("Некорректное время действия.")

    now = int(time.time())

    if timestamp > now + 30:
        raise SecurityError("Некорректное время действия.")

    if now - timestamp > max_age:
        raise SecurityError("Кнопка устарела. Открой меню заново.")


def validate_player_action(
    actor_id: int,
    expected_user_id: int,
    *,
    is_banned: bool = False,
    is_blocked: bool = False,
) -> None:
    actor_id = validate_user_id(actor_id)
    expected_user_id = validate_user_id(expected_user_id)

    if actor_id != expected_user_id:
        raise SecurityError("Это действие предназначено другому игроку.")

    if is_banned:
        raise SecurityError("Аккаунт заблокирован.")

    if is_blocked:
        raise SecurityError("Действия с этого аккаунта ограничены.")


def validate_game_membership(
    user_id: int,
    player_ids: list[int] | tuple[int, ...] | set[int],
) -> None:
    user_id = validate_user_id(user_id)

    members = {
        validate_user_id(player_id)
        for player_id in player_ids
    }

    if user_id not in members:
        raise SecurityError("Ты не участвуешь в этой игре.")


def validate_alive_player(
    user_id: int,
    alive_player_ids: list[int] | tuple[int, ...] | set[int],
) -> None:
    validate_game_membership(user_id, alive_player_ids)


def validate_action_context(
    context: ActionContext,
    *,
    current_phase: str | None = None,
    player_ids: list[int] | tuple[int, ...] | set[int] | None = None,
    alive_player_ids: list[int] | tuple[int, ...] | set[int] | None = None,
) -> None:
    validate_user_id(context.user_id)

    if context.game_id is not None and context.game_id <= 0:
        raise SecurityError("Некорректный ID игры.")

    if context.room_id is not None and context.room_id <= 0:
        raise SecurityError("Некорректный ID комнаты.")

    validate_callback_age(context.callback_timestamp)

    if current_phase is not None:
        validate_game_phase(
            current_phase,
            context.expected_phase,
        )

    if player_ids is not None:
        validate_game_membership(
            context.user_id,
            player_ids,
        )

    if alive_player_ids is not None:
        validate_alive_player(
            context.user_id,
            alive_player_ids,
        )
