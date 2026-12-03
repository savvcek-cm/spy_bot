"""
Обработчики личных игровых действий Spy Bot.
"""

import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database import games as game_db
from keyboards.main_menu import main_menu_keyboard
from services import player_manager
from services.game_manager import (
    GameManagerError,
    get_game_manager,
)
from states.game_states import PrivateGameStates\nfrom services.game_timers import schedule_game_timer, clear_game_timer\nfrom config import DEFAULT_ROUND_TIME
from utils.validators import validate_text

router = Router(name="private_game")
logger = logging.getLogger(__name__)


@router.callback_query(F.data == "game:profile")
async def open_game_profile(callback: CallbackQuery):
    """Открывает профиль игрока во время игры."""

    try:
        profile = await player_manager.get_profile(
            callback.from_user.id
        )

        nickname = profile.get("nickname") or "Не указан"

        await callback.message.answer(
            f"👤 <b>Твой игровой профиль</b>\n\n"
            f"Никнейм: <b>{nickname}</b>",
            parse_mode="HTML",
        )
        await callback.answer()

    except Exception:
        logger.exception("Не удалось открыть профиль игрока")
        await callback.answer(
            "Не удалось открыть профиль.",
            show_alert=True,
        )


@router.callback_query(F.data == "game:leave")
async def leave_game(callback: CallbackQuery):
    """Обрабатывает попытку выйти из текущей комнаты."""

    try:
        room = await player_manager.get_room(
            callback.from_user.id
        )

        if not room:
            await callback.answer(
                "Ты не находишься в комнате.",
                show_alert=True,
            )
            return

        await player_manager.leave_room(
            room_id=room["id"],
            user_id=callback.from_user.id,
        )

        await callback.message.edit_text(
            "Ты покинул игровую комнату.",
            reply_markup=main_menu_keyboard(),
        )
        await callback.answer()

    except Exception:
        logger.exception(
            "Ошибка выхода из игры: user_id=%s",
            callback.from_user.id,
        )
        await callback.answer(
            "Не удалось выйти из игры.",
            show_alert=True,
        )


@router.callback_query(F.data.regexp(r"^game:guess:\d+$"))
async def begin_spy_guess(
    callback: CallbackQuery,
    state: FSMContext,
):
    """Начинает ввод предполагаемой локации шпионом."""

    await state.clear()
    await state.set_state(PrivateGameStates.spy_guess)

    await callback.message.answer(
        "🕵️ <b>Угадай секретную локацию!</b>\n\n"
        "Напиши название места.\n"
        "Помни: количество попыток ограничено.",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(PrivateGameStates.spy_guess)
async def receive_spy_guess(
    message: Message,
    state: FSMContext,
):
    """Проверяет предположение шпиона."""

    guess = (message.text or "").strip()

    valid, error = validate_text(
        guess,
        min_length=2,
        max_length=100,
    )

    if not valid:
        await message.answer(f"⚠️ {error}")
        return

    try:
        manager = get_game_manager()

        game = await game_db.get_player_game(message.from_user.id)
        if game is None:
            raise GameManagerError("У тебя нет активной игры.")

        result = await manager.submit_spy_guess(
            game_id=game["id"],
            user_id=message.from_user.id,
            guess=guess,
        )

        await state.clear()

        if result.get("correct"):
            await clear_game_timer(game["id"])
            await message.answer(
                "🎯 <b>Ты угадал локацию!</b>\\n\\nШпионы получают победу!",
                parse_mode="HTML",
            )
            for player in await game_db.get_game_players(game["id"]):
                try:
                    await message.bot.send_message(
                        player["user_id"],
                        "🏆 <b>Игра завершена!</b> Шпион угадал локацию. Победили шпионы.",
                        parse_mode="HTML",
                    )
                except Exception:
                    logger.warning("Не удалось уведомить игрока %s о победе шпионов", player["user_id"])
        else:
            remaining = result.get("attempts_remaining", result.get("attempts_left"))
            if remaining is None:
                remaining = "?"
            await message.answer(
                "❌ Неверная локация.\\n\\n"
                f"Осталось попыток: <b>{remaining}</b>",
                parse_mode="HTML",
            )
            if remaining == 0:
                await clear_game_timer(game["id"])
                await schedule_game_timer(message.bot, game["id"], "discussion", DEFAULT_ROUND_TIME)
                for player in await game_db.get_game_players(game["id"]):
                    try:
                        await message.bot.send_message(
                            player["user_id"],
                            "💬 Шпион не угадал локацию. Обсуждение продолжается — организатор может открыть новое голосование.",
                            parse_mode="HTML",
                        )
                    except Exception:
                        logger.warning("Не удалось уведомить игрока %s о продолжении", player["user_id"])

    except GameManagerError as error:
        await message.answer(f"⚠️ {error}")
        await state.clear()

    except Exception:
        logger.exception(
            "Ошибка проверки локации: user_id=%s",
            message.from_user.id,
        )
        await message.answer(
            "Не удалось проверить ответ. Попробуй позже."
        )


@router.callback_query(F.data == "game:cancel_guess")
async def cancel_spy_guess(
    callback: CallbackQuery,
    state: FSMContext,
):
    """Отменяет ввод предполагаемой локации."""

    await state.clear()

    await callback.message.edit_text(
        "Ввод локации отменён."
    )
    await callback.answer()



@router.callback_query(F.data.regexp(r"^game:status:\d+$"))
async def show_game_status(callback: CallbackQuery):
    try:
        game_id = int(callback.data.rsplit(":", 1)[1])
        manager = get_game_manager()
        state = await manager.get_game_state_for_player(callback.from_user.id)
        if not state or state["game_id"] != game_id:
            await callback.answer("Активная игра не найдена.", show_alert=True)
            return
        role = "🕵️ Шпион" if state["role"] == "spy" else "🟢 Мирный житель"
        location = state.get("location")
        text = (
            "🎮 <b>Твоя игра</b>\\n\\n"
            f"Роль: <b>{role}</b>\\n"
            f"Статус: <b>{state['status']}</b>\\n"
            f"Этап: <b>{state['phase']}</b>\\n"
        )
        if location:
            text += f"Локация: <b>{location}</b>\\n"
        await callback.message.answer(text, parse_mode="HTML")
        await callback.answer()
    except Exception:
        logger.exception("Не удалось показать состояние игры")
        await callback.answer("Не удалось получить состояние.", show_alert=True)


@router.callback_query(F.data == "game:rules")
async def show_game_rules(callback: CallbackQuery):
    await callback.message.answer(
        "❓ <b>Правила</b>\\n\\n"
        "Мирные жители знают локацию, шпион — нет.\\n"
        "Общайтесь и задавайте вопросы, не называя место напрямую. "
        "Во время голосования выберите подозреваемого или пропустите голос. "
        "На отдельном этапе шпион может попытаться угадать локацию.",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "game:state")
async def show_private_game_state(callback: CallbackQuery):
    """Показывает личную информацию о текущей игре."""

    try:
        manager = get_game_manager()

        state = await manager.get_game_state_for_player(
            callback.from_user.id
        )

        if not state:
            await callback.answer(
                "Активная игра не найдена.",
                show_alert=True,
            )
            return

        role = state.get("role")

        if role == "spy":
            role_text = "🕵️ Ты — шпион."
        elif role:
            role_text = "👤 Ты — мирный игрок."
        else:
            role_text = "Роль пока не назначена."

        await callback.message.answer(
            f"🎮 <b>Твоя игра</b>\n\n{role_text}",
            parse_mode="HTML",
        )
        await callback.answer()

    except GameManagerError as error:
        await callback.answer(str(error), show_alert=True)

    except Exception:
        logger.exception("Ошибка получения состояния игры")
        await callback.answer(
            "Не удалось получить состояние игры.",
            show_alert=True,
        )
