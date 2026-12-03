"""
Клавиатуры непосредственно во время игры.
"""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def game_main_keyboard(
    game_id: int,
    can_vote: bool = True,
    can_guess: bool = False,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if can_vote:
        builder.button(
            text="🗳 Голосовать",
            callback_data=f"game:vote:{game_id}",
        )

    if can_guess:
        builder.button(
            text="🕵️ Угадать локацию",
            callback_data=f"game:guess:{game_id}",
        )

    builder.button(
        text="📋 Состояние игры",
        callback_data=f"game:status:{game_id}",
    )
    builder.button(
        text="❓ Правила",
        callback_data="game:rules",
    )

    builder.adjust(1)
    return builder.as_markup()


def players_keyboard(
    game_id: int,
    players: list[dict],
    *,
    action: str = "vote",
    excluded_user_id: int | None = None,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for player in players:
        user_id = int(player["user_id"])

        if user_id == excluded_user_id:
            continue

        if player.get("is_eliminated"):
            continue

        nickname = (
            player.get("nickname")
            or player.get("display_name")
            or f"Игрок {user_id}"
        )

        builder.button(
            text=f"👤 {nickname}",
            callback_data=f"game:{action}:{game_id}:{user_id}",
        )

    if action == "vote":
        builder.button(
            text="⏭ Пропустить голосование",
            callback_data=f"game:skip:{game_id}",
        )

    builder.button(
        text="⬅️ Назад",
        callback_data=f"game:status:{game_id}",
    )

    builder.adjust(1)
    return builder.as_markup()


def vote_confirmation_keyboard(
    game_id: int,
    target_user_id: int | None,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    target = target_user_id if target_user_id is not None else "skip"

    builder.button(
        text="✅ Подтвердить голос",
        callback_data=f"game:vote_confirm:{game_id}:{target}",
    )
    builder.button(
        text="⬅️ Изменить выбор",
        callback_data=f"game:vote:{game_id}",
    )

    builder.adjust(1)
    return builder.as_markup()


def spy_guess_confirmation_keyboard(
    game_id: int,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="✅ Подтвердить",
        callback_data=f"game:guess_confirm:{game_id}",
    )
    builder.button(
        text="⬅️ Изменить ответ",
        callback_data=f"game:guess:{game_id}",
    )

    builder.adjust(1)
    return builder.as_markup()


def game_result_keyboard(
    game_id: int,
    can_play_again: bool = True,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if can_play_again:
        builder.button(
            text="🔄 Сыграть ещё раз",
            callback_data=f"game:rematch:{game_id}",
        )

    builder.button(
        text="📊 Моя статистика",
        callback_data="menu:profile",
    )
    builder.button(
        text="🏠 Главное меню",
        callback_data="menu:home",
    )

    builder.adjust(1)
    return builder.as_markup()
