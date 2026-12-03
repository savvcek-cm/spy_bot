"""Обработчики игровых комнат Spy Bot."""

import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, FSInputFile
from pathlib import Path
from aiogram.exceptions import TelegramForbiddenError

from database import games as game_db
from keyboards.group_game import (
    play_menu_keyboard,
    room_actions_keyboard,
    room_creation_confirmation_keyboard,
    room_list_keyboard,
    location_categories_keyboard,
    locations_keyboard,
    game_host_controls_keyboard,
)
from services.player_manager import player_manager
from services.data_loader import load_categories, load_locations
from services.game_manager import get_game_manager, GameManagerError
from services.game_timers import schedule_game_timer, clear_game_timer
from services.lobby_animation import start_lobby_animation
from services.ui_theme import panel, player_name, progress_bar
from config import DEFAULT_ROUND_TIME, DEFAULT_VOTING_TIME
from keyboards.private_game import game_main_keyboard
from states.game_states import CreateRoomStates, JoinRoomStates
from utils.validators import validate_player_count, validate_room_name

router = Router(name="group_game")
logger = logging.getLogger(__name__)


def _photo_asset(kind: str, asset_id: str) -> Path:
    """Return a generated 16:9 photo asset path for a category or location."""
    return (
        Path(__file__).resolve().parent.parent
        / "assets" / "images" / "photo-pack" / kind
        / f"{asset_id}.jpg"
    )


async def _send_photo_panel(
    callback: CallbackQuery,
    photo_path: Path,
    caption: str,
    reply_markup,
) -> None:
    if photo_path.is_file():
        await callback.message.answer_photo(
            photo=FSInputFile(photo_path),
            caption=caption,
            reply_markup=reply_markup,
            parse_mode="HTML",
        )
        try:
            await callback.message.delete()
        except Exception:
            logger.debug("Could not remove previous text panel", exc_info=True)
    else:
        await callback.message.edit_text(
            caption,
            reply_markup=reply_markup,
            parse_mode="HTML",
        )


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
    is_owner = int(room["owner_id"]) == user_id
    is_member = any(int(player["user_id"]) == user_id for player in players)
    room_status = str(room["status"])
    is_started = room_status == "playing"
    ready_count = sum(bool(player["is_ready"]) for player in players)
    threshold = max(int(room["min_players"]), (len(players) * 70 + 99) // 100)
    status_label = {
        "waiting": "Ожидание игроков",
        "playing": "Игра идёт",
        "finished": "Завершена",
        "closed": "Закрыта",
    }.get(room_status, "Неизвестный статус")

    lines = [
        f"🔑 Код комнаты: <code>{room['room_code']}</code>",
        f"👥 Игроки: <b>{len(players)}/{room['max_players']}</b>",
        f"Статус: <b>{status_label}</b>",
        "",
        f"{progress_bar(ready_count, max(1, len(players)))} "
        f"<b>{ready_count}/{len(players)} готовы</b>",
        "",
        "<b>Участники операции:</b>",
    ]
    for player in players:
        nickname = (
            player["nickname"]
            or player["display_name"]
            or player["username"]
            or f"Игрок {player['user_id']}"
        )
        ready = "🟢" if player["is_ready"] else "◌"
        crown = "  ♛" if int(player["user_id"]) == int(room["owner_id"]) else ""
        lines.append(f"{ready} {player_name(str(nickname))}{crown}")

    if is_owner and not is_started:
        lines.extend([
            "",
            "Ты — организатор операции.",
            f"Для запуска необходимо: <b>{threshold}</b> готовых игроков.",
        ])
    elif not is_member:
        lines.extend(["", "Ты пока не участник комнаты."])

    await callback.message.edit_text(
        panel(str(room["title"] or "Комната без названия"), "\n".join(lines)),
        reply_markup=room_actions_keyboard(
            room_id=room_id,
            is_owner=is_owner,
            is_member=is_member,
            is_started=is_started,
        ),
        parse_mode="HTML",
    )

    if room_status == "waiting":
        start_lobby_animation(
            callback.bot,
            chat_id=callback.message.chat.id,
            message_id=callback.message.message_id,
            room_id=room_id,
            viewer_id=user_id,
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
    await player_manager.register(callback.from_user)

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
            chat_id=callback.message.chat.id,
            topic_id=getattr(callback.message, "message_thread_id", None),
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
    await player_manager.register(callback.from_user)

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
    await player_manager.register(message.from_user)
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



@router.callback_query(F.data.startswith("room:start:"))
async def begin_room_start(callback: CallbackQuery) -> None:
    try:
        room_id = int(callback.data.rsplit(":", 1)[1])
        room = await game_db.get_room(room_id)
        if room is None or room["status"] != "waiting":
            await _answer_error(callback, "Комната уже недоступна.")
            return
        if room["owner_id"] != callback.from_user.id:
            await _answer_error(callback, "Запустить игру может только организатор.")
            return
        players = await game_db.get_room_players(room_id)
        ready_count = sum(bool(player["is_ready"]) for player in players)
        threshold = max(int(room["min_players"]), (len(players) * 70 + 99) // 100)
        if len(players) < int(room["min_players"]):
            await _answer_error(callback, f"Нужно минимум {room['min_players']} игрока.")
            return
        if ready_count < threshold:
            await _answer_error(callback, f"Готовы {ready_count}/{len(players)}. Для старта нужно {threshold}.")
            return
        data = load_categories()
        categories = data.get("categories", []) if isinstance(data, dict) else data
        await _send_photo_panel(
            callback,
            _photo_asset("categories", "public_places"),
            "🗺 <b>Выбор локации</b>\n\nВыбери категорию:",
            location_categories_keyboard(categories, room_id),
        )
        await callback.answer()
    except Exception:
        logger.exception("Ошибка подготовки запуска комнаты")
        await _answer_error(callback, "Не удалось открыть выбор локации.")


@router.callback_query(F.data.startswith("room:category:"))
async def choose_location_category(callback: CallbackQuery) -> None:
    try:
        _, _, room_id_raw, category_id = callback.data.split(":", 3)
        room_id = int(room_id_raw)
        room = await game_db.get_room(room_id)
        if room is None or room["owner_id"] != callback.from_user.id or room["status"] != "waiting":
            await _answer_error(callback, "Нет доступа к этой комнате.")
            return
        data = load_locations()
        locations = data.get("locations", []) if isinstance(data, dict) else data
        selected = [item for item in locations if item.get("category_id") == category_id and item.get("is_active", True)]
        if not selected:
            await _answer_error(callback, "В этой категории пока нет локаций.")
            return
        cat_data = load_categories()
        categories = cat_data.get("categories", []) if isinstance(cat_data, dict) else cat_data
        category = next((item for item in categories if item.get("category_id") == category_id), None)
        title = category.get("title", "Локации") if category else "Локации"
        await _send_photo_panel(
            callback,
            _photo_asset("categories", category_id),
            f"📍 <b>{title}</b>\n\nВыбери место:",
            locations_keyboard(selected, room_id, category_id),
        )
        await callback.answer()
    except Exception:
        logger.exception("Ошибка выбора категории")
        await _answer_error(callback, "Не удалось загрузить локации.")


@router.callback_query(F.data.startswith("room:location:"))
async def start_room_game(callback: CallbackQuery) -> None:
    try:
        _, _, room_id_raw, location_id = callback.data.split(":", 3)
        room_id = int(room_id_raw)
        room = await game_db.get_room(room_id)
        if room is None or room["owner_id"] != callback.from_user.id or room["status"] != "waiting":
            await _answer_error(callback, "Нет доступа к запуску этой комнаты.")
            return
        loc_data = load_locations()
        locations = loc_data.get("locations", []) if isinstance(loc_data, dict) else loc_data
        location = next((item for item in locations if item.get("location_id") == location_id and item.get("is_active", True)), None)
        if location is None:
            await _answer_error(callback, "Локация не найдена.")
            return
        players = await game_db.get_room_players(room_id)
        ready_count = sum(bool(player["is_ready"]) for player in players)
        threshold = max(int(room["min_players"]), (len(players) * 70 + 99) // 100)
        if len(players) < int(room["min_players"]) or ready_count < threshold:
            await _answer_error(callback, "Условия старта изменились. Обнови комнату.")
            return

        unavailable = []
        for player in players:
            try:
                await callback.bot.send_message(
                    player["user_id"],
                    "🕵️ Spy Bot: проверка личного чата перед запуском. Сейчас начнётся раздача ролей.",
                )
            except TelegramForbiddenError:
                unavailable.append(str(player["user_id"]))
            except Exception:
                logger.exception("Не удалось проверить личный чат user_id=%s", player["user_id"])
                unavailable.append(str(player["user_id"]))
        if unavailable:
            await callback.message.edit_text(
                "⚠️ <b>Не удалось запустить игру</b>\n\n"
                "Эти игроки должны открыть личный чат с ботом и нажать /start:\n"
                + "\n".join(f"• <code>{item}</code>" for item in unavailable)
                + "\n\nПосле этого повтори запуск.",
                parse_mode="HTML",
                reply_markup=room_actions_keyboard(room_id, is_owner=True, is_member=True),
            )
            await callback.answer()
            return

        game_id = await get_game_manager().create_game(
            room_id=room_id,
            location_id=location_id,
            location_name=location["name"],
            spy_count=(2 if room["game_mode"] == "double_spy" and len(players) >= 5 else 1),
        )
        game_players = await game_db.get_game_players(game_id)
        delivery_failures: list[int] = []

        for player in game_players:
            if player["role"] == "spy":
                role_text = "🕵️ <b>ТВОЯ РОЛЬ: ШПИОН</b>\\n\\nТы не знаешь секретную локацию. Не выдай себя и попробуй вычислить место."
            else:
                role_text = f"🟢 <b>ТВОЯ РОЛЬ: МИРНЫЙ ЖИТЕЛЬ</b>\\n\\nСекретная локация: <b>{location['name']}</b>\\nОбщайся с другими и вычисли шпиона."

            try:
                await callback.bot.send_message(
                    player["user_id"],
                    f"🎮 <b>Игра началась!</b>\\n\\n{role_text}",
                    reply_markup=game_main_keyboard(game_id, can_vote=False, can_guess=False),
                    parse_mode="HTML",
                )
            except TelegramForbiddenError:
                delivery_failures.append(int(player["user_id"]))
            except Exception:
                logger.exception(
                    "Не удалось доставить роль; game_id=%s user_id=%s",
                    game_id,
                    player["user_id"],
                )
                delivery_failures.append(int(player["user_id"]))

        if delivery_failures:
            # A game must never remain active if even one participant did not
            # receive their private role. Cancel it and reopen the lobby.
            await game_db.cancel_game(game_id)
            db = await game_db.get_connection()
            await db.execute(
                """
                UPDATE rooms
                SET status = 'waiting',
                    is_locked = 0,
                    started_at = NULL,
                    finished_at = NULL
                WHERE id = ?
                """,
                (room_id,),
            )
            await db.commit()

            for player in game_players:
                try:
                    await callback.bot.send_message(
                        player["user_id"],
                        "🛑 Запуск отменён: не удалось доставить роли всем игрокам. Вернитесь в комнату и повторите запуск после проверки личных чатов.",
                    )
                except Exception:
                    logger.debug(
                        "Could not send failed-start notice to user_id=%s",
                        player["user_id"],
                        exc_info=True,
                    )

            await callback.message.edit_text(
                "⚠️ <b>Игра не запущена</b>\\n\\n"
                "Не удалось доставить роль следующим игрокам:\\n"
                + "\\n".join(f"• <code>{user_id}</code>" for user_id in delivery_failures)
                + "\\n\\nКомната возвращена в ожидание. Пусть игроки откроют личный чат с ботом и нажмут /start, затем повторите запуск.",
                parse_mode="HTML",
                reply_markup=room_actions_keyboard(room_id, is_owner=True, is_member=True),
            )
            await callback.answer("Не удалось раздать все роли. Игра отменена.", show_alert=True)
            return

        await _send_photo_panel(
            callback,
            _photo_asset("locations", location_id),
            "🚀 <b>Игра запущена!</b>\n\n"
            f"Локация: <b>{location['name']}</b>\n"
            f"Игроков: <b>{len(players)}</b>. Роли отправлены в личные сообщения.\n\n"
            "Управление раундами — кнопками ниже.",
            game_host_controls_keyboard(game_id),
        )
        await schedule_game_timer(callback.bot, game_id, "discussion", DEFAULT_ROUND_TIME)
        await callback.answer("Игра началась!")
    except (ValueError, GameManagerError) as error:
        logger.warning("Не удалось запустить игру: %s", error)
        await _answer_error(callback, str(error)[:180])
    except Exception:
        logger.exception("Ошибка запуска игры")
        await _answer_error(callback, "Не удалось запустить игру.")



async def _verify_game_host(callback: CallbackQuery, game_id: int):
    game = await game_db.get_game(game_id)
    if game is None:
        await _answer_error(callback, "Игра не найдена.")
        return None
    room = await game_db.get_room(game["room_id"])
    if room is None or room["owner_id"] != callback.from_user.id:
        await _answer_error(callback, "Управлять раундами может только организатор.")
        return None
    return game


@router.callback_query(F.data.startswith("game:host:voting:"))
async def host_start_voting(callback: CallbackQuery) -> None:
    try:
        game_id = int(callback.data.rsplit(":", 1)[1])
        game = await _verify_game_host(callback, game_id)
        if game is None:
            return
        manager = get_game_manager()
        if not await manager.start_voting(game_id):
            await _answer_error(callback, "Сейчас нельзя начать голосование.")
            return
        await clear_game_timer(game_id)
        players = await game_db.get_game_players(game_id)
        for player in players:
            if player["is_alive"]:
                await callback.bot.send_message(
                    player["user_id"],
                    "🗳 <b>Началось голосование!</b>\n\nВыбери игрока, которого считаешь шпионом, или пропусти голосование.",
                    reply_markup=game_main_keyboard(game_id, can_vote=True, can_guess=False),
                    parse_mode="HTML",
                )
        await schedule_game_timer(callback.bot, game_id, "voting", DEFAULT_VOTING_TIME)
        await callback.answer("Голосование открыто.")
    except Exception:
        logger.exception("Ошибка запуска голосования")
        await _answer_error(callback, "Не удалось открыть голосование.")


@router.callback_query(F.data.startswith("game:host:guess:"))
async def host_enable_spy_guess(callback: CallbackQuery) -> None:
    try:
        game_id = int(callback.data.rsplit(":", 1)[1])
        game = await _verify_game_host(callback, game_id)
        if game is None:
            return
        manager = get_game_manager()
        if not await manager.start_spy_guessing(game_id):
            await _answer_error(callback, "Сейчас нельзя перейти к угадыванию.")
            return
        await clear_game_timer(game_id)
        players = await game_db.get_game_players(game_id)
        for player in players:
            if player["role"] == "spy" and player["is_alive"]:
                await callback.bot.send_message(
                    player["user_id"],
                    "🕵️ <b>Твой шанс!</b>\n\nПопробуй угадать секретную локацию.",
                    reply_markup=game_main_keyboard(game_id, can_vote=False, can_guess=True),
                    parse_mode="HTML",
                )
        await schedule_game_timer(callback.bot, game_id, "guessing", DEFAULT_VOTING_TIME)
        await callback.answer("Шпиону отправлено приглашение.")
    except Exception:
        logger.exception("Ошибка перехода к угадыванию")
        await _answer_error(callback, "Не удалось перейти к угадыванию.")



@router.callback_query(F.data.startswith("game:host:resume:"))
async def host_resume_discussion(callback: CallbackQuery) -> None:
    try:
        game_id = int(callback.data.rsplit(":", 1)[1])
        game = await _verify_game_host(callback, game_id)
        if game is None:
            return
        if game["status"] != "started" or game["phase"] != "guessing":
            await _answer_error(callback, "Продолжить обсуждение можно после этапа угадывания.")
            return
        await clear_game_timer(game_id)
        if not await game_db.set_game_phase(game_id, "questions", "started"):
            await _answer_error(callback, "Не удалось продолжить обсуждение.")
            return
        players = await game_db.get_game_players(game_id)
        for player in players:
            if player["is_alive"]:
                try:
                    await callback.bot.send_message(
                        player["user_id"],
                        "💬 <b>Обсуждение продолжается.</b> Ждите следующего голосования.",
                        parse_mode="HTML",
                    )
                except Exception:
                    logger.warning("Не удалось уведомить игрока %s", player["user_id"])
        await schedule_game_timer(callback.bot, game_id, "discussion", DEFAULT_ROUND_TIME)
        await callback.answer("Обсуждение продолжается.")
    except Exception:
        logger.exception("Ошибка возврата к обсуждению")
        await _answer_error(callback, "Не удалось продолжить игру.")


@router.callback_query(F.data.startswith("game:host:cancel:"))
async def host_cancel_game(callback: CallbackQuery) -> None:
    try:
        game_id = int(callback.data.rsplit(":", 1)[1])
        game = await _verify_game_host(callback, game_id)
        if game is None:
            return
        await clear_game_timer(game_id)
        await get_game_manager().cancel(game_id)
        players = await game_db.get_game_players(game_id)
        for player in players:
            try:
                await callback.bot.send_message(player["user_id"], "🛑 Игра отменена организатором.")
            except Exception:
                logger.warning("Не удалось уведомить игрока об отмене: %s", player["user_id"])
        await callback.message.edit_text("🛑 <b>Игра отменена.</b>", parse_mode="HTML")
        await callback.answer("Игра отменена.")
    except Exception:
        logger.exception("Ошибка отмены игры")
        await _answer_error(callback, "Не удалось отменить игру.")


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
