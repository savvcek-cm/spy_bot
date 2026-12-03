"""
Система голосования в Spy Bot.
"""

import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery

from keyboards.private_game import (
    players_keyboard,
    vote_confirmation_keyboard,
)
from services.game_manager import (
    GameManagerError,
    get_game_manager,
)

router = Router(name="voting")
logger = logging.getLogger(__name__)


@router.callback_query(F.data == "game:vote")
async def begin_voting(callback: CallbackQuery):
    """Показывает список игроков для голосования."""

    try:
        manager = get_game_manager()

        game_state = await manager.get_game_state_for_player(
            callback.from_user.id
        )

        if not game_state:
            await callback.answer(
                "Активная игра не найдена.",
                show_alert=True,
            )
            return

        players = game_state.get("players", [])

        available_players = [
            player
            for player in players
            if player.get("user_id") != callback.from_user.id
            and player.get("is_alive", True)
        ]

        if not available_players:
            await callback.answer(
                "Нет доступных игроков для голосования.",
                show_alert=True,
            )
            return

        await callback.message.edit_text(
            "🗳 <b>Голосование</b>\n\n"
            "Выбери игрока, которого считаешь шпионом:",
            reply_markup=players_keyboard(
                available_players,
                callback_prefix="vote:target",
            ),
            parse_mode="HTML",
        )

        await callback.answer()

    except Exception:
        logger.exception(
            "Ошибка открытия голосования: user_id=%s",
            callback.from_user.id,
        )
        await callback.answer(
            "Не удалось открыть голосование.",
            show_alert=True,
        )


@router.callback_query(F.data.startswith("vote:target:"))
async def select_vote_target(callback: CallbackQuery):
    """Подтверждает выбор цели голосования."""

    try:
        target_id = int(callback.data.split(":")[-1])

        if target_id == callback.from_user.id:
            await callback.answer(
                "Нельзя голосовать против себя.",
                show_alert=True,
            )
            return

        await callback.message.edit_text(
            "🗳 <b>Подтверждение голоса</b>\n\n"
            "Ты уверен, что хочешь проголосовать против этого игрока?",
            reply_markup=vote_confirmation_keyboard(target_id),
            parse_mode="HTML",
        )

        await callback.answer()

    except (ValueError, IndexError):
        await callback.answer(
            "Некорректный выбор игрока.",
            show_alert=True,
        )

    except Exception:
        logger.exception("Ошибка выбора цели голосования")
        await callback.answer(
            "Не удалось выбрать игрока.",
            show_alert=True,
        )


@router.callback_query(F.data.startswith("vote:confirm:"))
async def confirm_vote(callback: CallbackQuery):
    """Отправляет голос и проверяет результат."""

    try:
        target_id = int(callback.data.split(":")[-1])
        manager = get_game_manager()

        result = await manager.submit_vote(
            voter_id=callback.from_user.id,
            target_id=target_id,
        )

        if result.get("resolved"):
            await callback.message.edit_text(
                "🗳 <b>Голосование завершено.</b>\n\n"
                "Результат будет объявлен всем игрокам.",
                parse_mode="HTML",
            )
        else:
            await callback.message.edit_text(
                "✅ Твой голос принят.\n\n"
                "Ожидаем остальных игроков.",
                parse_mode="HTML",
            )

        await callback.answer("Голос принят.")

    except (ValueError, IndexError):
        await callback.answer(
            "Некорректные данные голосования.",
            show_alert=True,
        )

    except GameManagerError as error:
        await callback.answer(str(error), show_alert=True)

    except Exception:
        logger.exception(
            "Ошибка отправки голоса: user_id=%s",
            callback.from_user.id,
        )
        await callback.answer(
            "Не удалось отправить голос.",
            show_alert=True,
        )


@router.callback_query(F.data == "vote:skip")
async def skip_vote(callback: CallbackQuery):
    """Голосует за пропуск голосования."""

    try:
        manager = get_game_manager()

        result = await manager.submit_vote(
            voter_id=callback.from_user.id,
            target_id=None,
            vote_type="skip",
        )

        if result.get("resolved"):
            text = (
                "⏭ <b>Голосование завершено.</b>\n\n"
                "Результат пропуска будет объявлен."
            )
        else:
            text = (
                "✅ Твой голос за пропуск принят.\n\n"
                "Ожидаем остальных игроков."
            )

        await callback.message.edit_text(
            text,
            parse_mode="HTML",
        )
        await callback.answer("Голос принят.")

    except GameManagerError as error:
        await callback.answer(str(error), show_alert=True)

    except Exception:
        logger.exception("Ошибка голосования за пропуск")
        await callback.answer(
            "Не удалось отправить голос.",
            show_alert=True,
        )


@router.callback_query(F.data == "vote:cancel")
async def cancel_vote(callback: CallbackQuery):
    """Отменяет выбор цели."""

    await callback.message.edit_text(
        "Голосование не отправлено."
    )
    await callback.answer()
