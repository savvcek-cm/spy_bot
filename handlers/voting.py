"""Согласованная с клавиатурами система голосования Spy Bot."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery

from keyboards.private_game import players_keyboard, vote_confirmation_keyboard, game_result_keyboard
from database import games as game_db
from services.game_timers import schedule_game_timer, clear_game_timer
from config import DEFAULT_ROUND_TIME
from services.game_manager import GameManagerError, get_game_manager

router = Router(name="voting")
logger = logging.getLogger(__name__)


async def _show_targets(callback: CallbackQuery, game_id: int) -> None:
    manager = get_game_manager()
    state = await manager.get_game_state_for_player(callback.from_user.id)
    if not state or state["game_id"] != game_id:
        await callback.answer("Эта игра тебе недоступна.", show_alert=True)
        return
    if not state.get("is_alive"):
        await callback.answer("Выбывшие игроки не голосуют.", show_alert=True)
        return
    players = [
        player for player in state.get("players", [])
        if player.get("is_alive", True)
        and player.get("user_id") != callback.from_user.id
    ]
    if not players:
        await callback.answer("Нет доступных целей для голосования.", show_alert=True)
        return
    await callback.message.edit_text(
        "🗳 <b>Голосование</b>\n\nВыбери игрока, которого считаешь шпионом:",
        reply_markup=players_keyboard(
            game_id,
            players,
            action="vote",
            excluded_user_id=callback.from_user.id,
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.regexp(r"^game:vote:\d+$"))
async def begin_voting(callback: CallbackQuery) -> None:
    try:
        game_id = int(callback.data.rsplit(":", 1)[1])
        await _show_targets(callback, game_id)
    except Exception:
        logger.exception("Не удалось открыть голосование")
        await callback.answer("Не удалось открыть голосование.", show_alert=True)


@router.callback_query(F.data.regexp(r"^game:vote:\d+:\d+$"))
async def select_vote_target(callback: CallbackQuery) -> None:
    try:
        _, _, game_id_raw, target_raw = callback.data.split(":")
        game_id, target_id = int(game_id_raw), int(target_raw)
        if target_id == callback.from_user.id:
            await callback.answer("Нельзя голосовать против себя.", show_alert=True)
            return
        state = await get_game_manager().get_game_state_for_player(callback.from_user.id)
        if not state or state["game_id"] != game_id:
            await callback.answer("Игра не найдена.", show_alert=True)
            return
        eligible = {
            int(p["user_id"]) for p in state.get("players", [])
            if p.get("is_alive", True)
        }
        if target_id not in eligible:
            await callback.answer("Этот игрок больше не участвует.", show_alert=True)
            return
        await callback.message.edit_text(
            "🗳 <b>Подтверждение голоса</b>\n\nПодтвердить выбор?",
            reply_markup=vote_confirmation_keyboard(game_id, target_id),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Ошибка выбора цели голосования")
        await callback.answer("Некорректный выбор.", show_alert=True)


async def _submit(callback: CallbackQuery, game_id: int, target_id: int | None, vote_type: str) -> None:
    try:
        manager = get_game_manager()
        state = await manager.get_game_state_for_player(callback.from_user.id)
        if not state or state["game_id"] != game_id:
            await callback.answer("Активная игра не найдена.", show_alert=True)
            return
        result = await manager.submit_vote(
            game_id=game_id,
            voter_id=callback.from_user.id,
            target_id=target_id,
            vote_type=vote_type,
        )
        if result.get("resolved"):
            resolved = result.get("result") or {}
            status = resolved.get("result", "completed")
            if status == "skipped":
                message = "⏭ Голосование завершено: игроки решили пропустить."
            elif status == "tie":
                message = "🤝 Ничья. Никто не выбыл."
            else:
                message = "🗳 Голосование завершено."
                eliminated = resolved.get("eliminated", [])
                if eliminated:
                    message += "\nВыбывший игрок: " + ", ".join(map(str, eliminated))
                winner = resolved.get("winner")
                if winner:
                    message += "\n🏆 Победили " + ("шпионы" if winner == "spies" else "мирные жители") + "!"
            await callback.message.edit_text(message)
            game_state = await manager.get_game_state(game_id)
            finished = game_state.get("status") == "finished"
            if finished:
                await clear_game_timer(game_id)
            elif game_state.get("status") == "started" and game_state.get("phase") == "questions":
                await schedule_game_timer(callback.bot, game_id, "discussion", DEFAULT_ROUND_TIME)
            for player in await game_db.get_game_players(game_id):
                try:
                    await callback.bot.send_message(
                        player["user_id"],
                        message,
                        reply_markup=game_result_keyboard(game_id, can_play_again=False) if finished else None,
                        parse_mode="HTML",
                    )
                except Exception:
                    logger.warning("Не удалось разослать результат голосования user_id=%s", player["user_id"])
        else:
            await callback.message.edit_text(
                "✅ Твой голос принят.\n\nОжидаем остальных игроков."
            )
        await callback.answer("Голос принят.")
    except GameManagerError as error:
        await callback.answer(str(error), show_alert=True)
    except Exception:
        logger.exception("Ошибка отправки голоса")
        await callback.answer("Не удалось отправить голос.", show_alert=True)


@router.callback_query(F.data.regexp(r"^game:vote_confirm:\d+:\d+$"))
async def confirm_vote(callback: CallbackQuery) -> None:
    try:
        _, _, game_id_raw, target_raw = callback.data.split(":")
        await _submit(callback, int(game_id_raw), int(target_raw), "player")
    except ValueError:
        await callback.answer("Некорректные данные.", show_alert=True)


@router.callback_query(F.data.regexp(r"^game:vote_confirm:\d+:skip$"))
async def confirm_skip(callback: CallbackQuery) -> None:
    try:
        game_id = int(callback.data.split(":")[2])
        await _submit(callback, game_id, None, "skip")
    except ValueError:
        await callback.answer("Некорректные данные.", show_alert=True)


@router.callback_query(F.data.regexp(r"^game:skip:\d+$"))
async def skip_vote(callback: CallbackQuery) -> None:
    try:
        game_id = int(callback.data.rsplit(":", 1)[1])
        await _submit(callback, game_id, None, "skip")
    except ValueError:
        await callback.answer("Некорректные данные.", show_alert=True)
