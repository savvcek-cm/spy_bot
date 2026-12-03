from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def profile_keyboard(user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Статистика", callback_data=f"profile:stats:{user_id}")
    builder.button(text="🏆 Достижения", callback_data=f"profile:achievements:{user_id}")
    builder.button(text="🎖 Уровень и ранг", callback_data=f"profile:level:{user_id}")
    builder.button(text="✏️ Изменить профиль", callback_data="profile:edit")
    builder.button(text="⬅️ Главное меню", callback_data="menu:home")
    builder.adjust(2, 1, 1, 1)
    return builder.as_markup()


def profile_edit_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📝 Изменить ник", callback_data="profile:edit:nickname")
    builder.button(text="📖 Изменить описание", callback_data="profile:edit:description")
    builder.button(text="⬅️ Назад", callback_data="menu:profile")
    builder.adjust(1)
    return builder.as_markup()


def statistics_keyboard(user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🏆 Общий рейтинг", callback_data="leaderboard:xp")
    builder.button(text="🎯 Рейтинг побед", callback_data="leaderboard:wins")
    builder.button(text="⬅️ К профилю", callback_data=f"profile:view:{user_id}")
    builder.adjust(1)
    return builder.as_markup()


def achievements_keyboard(
    page: int = 0,
    total_pages: int = 1,
    user_id: int | None = None,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if page > 0:
        builder.button(
            text="⬅️",
            callback_data=f"profile:achievements:{user_id}:{page - 1}",
        )

    if page + 1 < total_pages:
        builder.button(
            text="➡️",
            callback_data=f"profile:achievements:{user_id}:{page + 1}",
        )

    builder.button(
        text="⬅️ К профилю",
        callback_data=f"profile:view:{user_id}" if user_id else "menu:profile",
    )
    builder.adjust(2, 1)
    return builder.as_markup()
