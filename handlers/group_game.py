"""Обработчики игровых комнат Spy Bot."""

import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database import games as game_db
from keyboards.group_game import (
    play_menu_keyboard,
    room_actions_keyboard,
    room_creation_confirmation_keyboard,
    room_list_keyboard,
)
from services.player_manager import player_manager
from states.game_states import CreateRoomStates, JoinRoomStates
from utils.validators import validate_player_count, validate_room_name

router = Router(name="group_game")
logger = logging.getLogger(__name__)


async def _answer_error(callback: CallbackQuery, message: str) -> None:
    await callback.answer(message, show_alert=True)


async def _show_room(
    callback: CallbackQuery,
    room_id: int,
) -> None:
    room = await game_db.get_room(room_id)

    if room is None:
        await _answer_error(callback, "Комната не найдена.")
        return

    user_id = callback.from_user.id
    players = await game_db.get_room_players(room_id)

    is_owner = room["owner_id"] == user_id
    is_member = any(player["user_id"] == user_id for player in players)
    is_started = room["status"] == "playing"

    lines = [
        f"🏠 <b>{room['title'] or 'Комната без названия'}</b>",
        "",
        f"Код: <code>{room['room_code']}</code>",
        f"Игроки: <b>{len(players)}/{room['max_players']}</b>",
        f"Статус: <b>{'Игра идёт' if is_started else 'Ожидание игроков'}</b>",
        "",
        "<b>Участники:</b>",
    ]

    for player in players:
        nickname = (
            player["nickname"]
            or player["display_name"]
            or player["username"]
            or f"Игрок {player['user_id']}"
        )
        ready = "✅" if player["is_ready"] else "⏳"
        owner_mark = " 👑" if player["user_id"] == room["owner_id"] else ""
        lines.append(f"{ready} {nickname}{owner_mark}")

    if is_owner and not is_started:
        lines.extend(["", "Ты организатор этой комнаты."])

    if not is_member:
        lines.extend(["", "Ты пока не участник комнаты."])

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=room_actions_keyboard(
            room_id=room_id,
            is_owner=is_owner,
            is_member=is_member,
            is_started=is_started,
        ),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "menu:play")
async def open_play_menu(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "🎮 <b>Игровой центр</b>\n\nВыбери действие:",
        reply_markup=play_menu_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "room:create")
async def begin_room_creation(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await state.clear()

    if not await player_manager.is_available(callback.from_user.id):
        await _answer_error(
            callback,
            "Сначала выйди из текущей комнаты или игры.",
        )
        return

    await state.set_state(CreateRoomStates.waiting_for_name)
    await callback.message.edit_text(
        "🏠 <b>Создание комнаты</b>\n\n"
        "Отправь название комнаты (от 3 до 32 символов).",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(CreateRoomStates.waiting_for_name)
async def receive_room_name(
    message: Message,
    state: FSMContext,
) -> None:
    valid, error, name = validate_room_name(message.text or "")

    if not valid:
        await message.answer(f"⚠️ {error}")
        return

    await state.update_data(room_name=name)
    await state.set_state(CreateRoomStates.max_players)
    await message.answer(
        "👥 Сколько игроков сможет участвовать?\n"
        "Укажи число от 3 до 12."
    )


@router.message(CreateRoomStates.max_players)
async def receive_max_players(
    message: Message,
    state: FSMContext,
) -> None:
    valid, error, count = validate_player_count(message.text or "")

    if not valid:
        await message.answer(f"⚠️ {error}")
        return

    await state.update_data(max_players=count)
    data = await state.get_data()
    await state.set_state(CreateRoomStates.confirming_creation)

    await message.answer(
        "📝 <b>Проверь настройки комнаты</b>\n\n"
        f"Название: <b>{data['room_name']}</b>\n"
        f"Максимум игроков: <b>{count}</b>\n\n"
        "Создать комнату?",
        reply_markup=room_creation_confirmation_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(
    CreateRoomStates.confirming_creation,
    F.data == "room:confirm_create",
)
async def confirm_room_creation(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    user_id = callback.from_user.id
    data = await state.get_data()

    try:
        if not await player_manager.is_available(user_id):
            await state.clear()
            await _answer_error(
                callback,
                "Ты уже находишься в другой комнате или игре.",
            )
            return

        room = await game_db.create_room(
            owner_id=user_id,
            title=data["room_name"],
            max_players=data["max_players"],
        )

        await state.clear()
        await callback.message.edit_text(
            "✅ <b>Комната создана!</b>\n\n"
            f"Название: <b>{room['title']}</b>\n"
            f"Код: <code>{room['room_code']}</code>\n\n"
            "Приглашай друзей!",
            reply_markup=room_actions_keyboard(
                room_id=room["id"],
                is_owner=True,
                is_member=True,
            ),
            parse_mode="HTML",
        )

    except Exception:
        logger.exception("Ошибка создания комнаты: user_id=%s", user_id)
        await _answer_error(callback, "Не удалось создать комнату.")

    finally:
        await callback.answer()


@router.callback_query(F.data == "room:cancel_create")
async def cancel_room_creation(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await state.clear()
    await callback.message.edit_text(
        "Создание комнаты отменено.",
        reply_markup=play_menu_keyboard(),
    )
    await callback.answer()


async def _show_public_rooms(
    callback: CallbackQuery,
    page: int = 0,
) -> None:
    rooms = await game_db.list_public_rooms(limit=100)

    if not rooms:
        await callback.message.edit_text(
            "🌍 <b>Публичные комнаты</b>\n\n"
            "Свободных комнат пока нет.",
            reply_markup=play_menu_keyboard(),
            parse_mode="HTML",
        )
        return

    await callback.message.edit_text(
        "🌍 <b>Публичные комнаты</b>\n\n"
        "Нажми на комнату, чтобы присоединиться:",
        reply_markup=room_list_keyboard(rooms, page=page),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "room:list")
async def show_public_rooms(callback: CallbackQuery) -> None:
    try:
        await _show_public_rooms(callback)
        await callback.answer()
    except Exception:
        logger.exception("Ошибка загрузки публичных комнат")
        await _answer_error(callback, "Не удалось загрузить комнаты.")


@router.callback_query(F.data.startswith("rooms:page:"))
async def change_rooms_page(callback: CallbackQuery) -> None:
    try:
        page = int(callback.data.rsplit(":", 1)[1])
        await _show_public_rooms(callback, page=max(0, page))
        await callback.answer()
    except Exception:
        logger.exception("Ошибка переключения страниц комнат")
        await _answer_error(callback, "Не удалось открыть страницу.")


async def _join_room(
    callback: CallbackQuery,
    room_id: int,
) -> None:
    user_id = callback.from_user.id

    if not await player_manager.is_available(user_id):
        await _answer_error(
            callback,
            "Ты уже находишься в другой комнате или игре.",
        )
        return

    room = await game_db.get_room(room_id)

    if room is None or room["status"] != "waiting":
        await _answer_error(callback, "Комната уже недоступна.")
        return

    joined = await player_manager.join_room(room_id, user_id)

    if not joined:
        await _answer_error(
            callback,
            "Не удалось войти. Возможно, комната заполнена.",
        )
        return

    await _show_room(callback, room_id)


@router.callback_query(F.data.startswith("rooms:join:"))
async def join_room_from_list(callback: CallbackQuery) -> None:
    try:
        room_id = int(callback.data.rsplit(":", 1)[1])
        await _join_room(callback, room_id)
        await callback.answer()
    except (ValueError, IndexError):
        await _answer_error(callback, "Некорректный номер комнаты.")
    except Exception:
        logger.exception("Ошибка подключения к комнате")
        await _answer_error(callback, "Не удалось присоединиться.")


@router.callback_query(F.data == "room:join_code")
async def begin_join_by_code(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await state.clear()

    if not await player_manager.is_available(callback.from_user.id):
        await _answer_error(
            callback,
            "Сначала выйди из текущей комнаты или игры.",
        )
        return

    await state.set_state(JoinRoomStates.waiting_for_room_code)
    await callback.message.edit_text(
        "🔑 Отправь шестизначный код комнаты."
    )
    await callback.answer()


@router.message(JoinRoomStates.waiting_for_room_code)
async def receive_room_code(
    message: Message,
    state: FSMContext,
) -> None:
    code = (message.text or "").strip().upper()

    if len(code) != 6 or not code.isalnum():
        await message.answer("⚠️ Код должен состоять из 6 букв или цифр.")
        return

    room = await game_db.get_room_by_code(code)

    if room is None or room["status"] != "waiting":
        await message.answer("Комната не найдена или уже закрыта.")
        return

    joined = await player_manager.join_room(room["id"], message.from_user.id)

    if not joined:
        await message.answer(
            "Не удалось войти. Возможно, комната заполнена "
            "или ты уже находишься в другой комнате."
        )
        return

    await state.clear()
    players = await game_db.get_room_players(room["id"])

    await message.answer(
        "✅ <b>Ты присоединился к комнате!</b>\n\n"
        f"Название: <b>{room['title'] or 'Без названия'}</b>\n"
        f"Игроков: <b>{len(players)}/{room['max_players']}</b>",
        reply_markup=room_actions_keyboard(
            room_id=room["id"],
            is_owner=False,
            is_member=True,
        ),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("room:refresh:"))
async def refresh_room(callback: CallbackQuery) -> None:
    try:
        room_id = int(callback.data.rsplit(":", 1)[1])
        await _show_room(callback, room_id)
        await callback.answer("Обновлено.")
    except Exception:
        logger.exception("Ошибка обновления комнаты")
        await _answer_error(callback, "Не удалось обновить комнату.")


@router.callback_query(F.data.startswith("room:ready:"))
async def toggle_ready(callback: CallbackQuery) -> None:
    try:
        room_id = int(callback.data.rsplit(":", 1)[1])
        players = await game_db.get_room_players(room_id)

        player = next(
            (p for p in players if p["user_id"] == callback.from_user.id),
            None,
        )

        if player is None:
            await _answer_error(callback, "Ты не состоишь в этой комнате.")
            return

        success = await player_manager.set_ready(
            room_id=room_id,
            user_id=callback.from_user.id,
            is_ready=not bool(player["is_ready"]),
        )

        if not success:
            await _answer_error(callback, "Не удалось изменить готовность.")
            return

        await _show_room(callback, room_id)
        await callback.answer("Готовность обновлена.")

    except Exception:
        logger.exception("Ошибка изменения готовности")
        await _answer_error(callback, "Не удалось изменить готовность.")


@router.callback_query(F.data.startswith("room:leave:"))
async def leave_room(callback: CallbackQuery) -> None:
    try:
        room_id = int(callback.data.rsplit(":", 1)[1])
        success = await player_manager.leave_room(
            room_id=room_id,
            user_id=callback.from_user.id,
        )

        if not success:
            await _answer_error(
                callback,
                "Не удалось покинуть комнату. Возможно, ты организатор.",
            )
            return

        await callback.message.edit_text(
            "Ты покинул комнату.",
            reply_markup=play_menu_keyboard(),
        )
        await callback.answer()

    except Exception:
        logger.exception("Ошибка выхода из комнаты")
        await _answer_error(callback, "Не удалось покинуть комнату.")


@router.callback_query(F.data.startswith("room:close:"))
async def close_room(callback: CallbackQuery) -> None:
    try:
        room_id = int(callback.data.rsplit(":", 1)[1])
        success = await game_db.close_room(
            room_id,
            callback.from_user.id,
        )

        if not success:
            await _answer_error(
                callback,
                "Закрыть комнату может только её организатор.",
            )
            return

        await callback.message.edit_text(
            "🔒 Комната закрыта.",
            reply_markup=play_menu_keyboard(),
        )
        await callback.answer()

    except Exception:
        logger.exception("Ошибка закрытия комнаты")
        await _answer_error(callback, "Не удалось закрыть комнату.")
