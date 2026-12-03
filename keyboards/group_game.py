"""Клавиатуры игровых комнат Spy Bot."""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def play_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🌍 Публичные комнаты", callback_data="room:list")
    builder.button(text="🏠 Создать комнату", callback_data="room:create")
    builder.button(text="🔑 Войти по коду", callback_data="room:join_code")
    builder.button(text="⬅️ Главное меню", callback_data="menu:home")
    builder.adjust(1)
    return builder.as_markup()


def room_creation_confirmation_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Создать комнату", callback_data="room:confirm_create")
    builder.button(text="❌ Отмена", callback_data="room:cancel_create")
    builder.adjust(1)
    return builder.as_markup()


def room_actions_keyboard(
    room_id: int,
    is_owner: bool = False,
    is_member: bool = False,
    is_started: bool = False,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if is_member and not is_started:
        builder.button(
            text="🔄 Изменить готовность",
            callback_data=f"room:ready:{room_id}",
        )
        if not is_owner:
            builder.button(
                text="🚪 Покинуть комнату",
                callback_data=f"room:leave:{room_id}",
            )

    if is_owner and not is_started:
        builder.button(
            text="🚀 Начать игру",
            callback_data=f"room:start:{room_id}",
        )
        builder.button(
            text="🔒 Закрыть комнату",
            callback_data=f"room:close:{room_id}",
        )

    builder.button(
        text="🔄 Обновить",
        callback_data=f"room:refresh:{room_id}",
    )
    builder.button(
        text="🌍 К списку комнат",
        callback_data="room:list",
    )
    builder.adjust(1)
    return builder.as_markup()


def room_list_keyboard(
    rooms: list,
    page: int = 0,
    page_size: int = 5,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    start = max(0, page) * page_size
    visible_rooms = rooms[start:start + page_size]

    for room in visible_rooms:
        room_id = int(room["id"])
        title = room["title"] or "Без названия"
        players = int(room["players_count"])
        maximum = int(room["max_players"])

        builder.button(
            text=f"🎮 {title} · {players}/{maximum}",
            callback_data=f"rooms:join:{room_id}",
        )

    if page > 0:
        builder.button(
            text="⬅️ Назад",
            callback_data=f"rooms:page:{page - 1}",
        )

    if start + page_size < len(rooms):
        builder.button(
            text="➡️ Далее",
            callback_data=f"rooms:page:{page + 1}",
        )

    builder.button(text="🔄 Обновить", callback_data="room:list")
    builder.button(text="⬅️ В игровое меню", callback_data="menu:play")
    builder.adjust(1)
    return builder.as_markup()



def location_categories_keyboard(categories: list[dict], room_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for category in categories:
        if not category.get("is_active", True):
            continue
        category_id = str(category.get("category_id", ""))
        title = str(category.get("title", "Категория"))[:50]
        icon = str(category.get("icon", "📍"))
        if category_id:
            builder.button(
                text=f"{icon} {title}",
                callback_data=f"room:category:{room_id}:{category_id}",
            )
    builder.button(text="⬅️ К комнате", callback_data=f"room:refresh:{room_id}")
    builder.adjust(1)
    return builder.as_markup()


def locations_keyboard(locations: list[dict], room_id: int, category_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for location in locations:
        if not location.get("is_active", True):
            continue
        location_id = str(location.get("location_id", ""))
        title = str(location.get("name", "Локация"))[:45]
        if location_id:
            builder.button(
                text=f"📍 {title}",
                callback_data=f"room:location:{room_id}:{location_id}",
            )
    builder.button(
        text="⬅️ К категориям",
        callback_data=f"room:start:{room_id}",
    )
    builder.adjust(1)
    return builder.as_markup()



def game_host_controls_keyboard(game_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🗳 Начать голосование", callback_data=f"game:host:voting:{game_id}")
    builder.button(text="🕵️ Дать шпиону шанс угадать", callback_data=f"game:host:guess:{game_id}")
    builder.button(text="▶️ Продолжить обсуждение", callback_data=f"game:host:resume:{game_id}")
    builder.button(text="🛑 Отменить игру", callback_data=f"game:host:cancel:{game_id}")
    builder.adjust(1)
    return builder.as_markup()
