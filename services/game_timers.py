"""Persistent phase timers for Spy Bot games.

Deadlines are stored in SQLite and restored after process restarts.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot

from config import DEFAULT_ROUND_TIME, DEFAULT_VOTING_TIME
from database import games as game_db
from database.connection import get_connection
from keyboards.private_game import game_main_keyboard
from services.game_manager import get_game_manager

logger = logging.getLogger(__name__)
_tasks: dict[int, asyncio.Task] = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_deadline(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


async def clear_game_timer(game_id: int) -> None:
    task = _tasks.pop(game_id, None)
    if task and task is not asyncio.current_task():
        task.cancel()
    db = await get_connection()
    await db.execute("DELETE FROM game_timers WHERE game_id = ?", (game_id,))
    await db.commit()


async def schedule_game_timer(
    bot: Bot,
    game_id: int,
    timer_type: str,
    duration_seconds: int,
) -> None:
    if timer_type not in {"discussion", "voting", "guessing"}:
        raise ValueError("Unsupported game timer type")
    duration_seconds = max(1, int(duration_seconds))
    deadline = (_now() + timedelta(seconds=duration_seconds)).isoformat()
    db = await get_connection()
    await db.execute(
        """
        INSERT INTO game_timers (game_id, timer_type, deadline_at, updated_at)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(game_id) DO UPDATE SET
            timer_type = excluded.timer_type,
            deadline_at = excluded.deadline_at,
            updated_at = CURRENT_TIMESTAMP
        """,
        (game_id, timer_type, deadline),
    )
    await db.commit()
    old = _tasks.pop(game_id, None)
    if old and old is not asyncio.current_task():
        old.cancel()
    _tasks[game_id] = asyncio.create_task(
        _wait_until_deadline(bot, game_id, timer_type, deadline),
        name=f"spy-game-timer-{game_id}-{timer_type}",
    )


async def _wait_until_deadline(
    bot: Bot,
    game_id: int,
    timer_type: str,
    deadline: str,
) -> None:
    try:
        delay = max(0.0, (_parse_deadline(deadline) - _now()).total_seconds())
        await asyncio.sleep(delay)
        db = await get_connection()
        async with db.execute(
            "SELECT timer_type, deadline_at FROM game_timers WHERE game_id = ?",
            (game_id,),
        ) as cursor:
            row = await cursor.fetchone()
        if row is None or row["timer_type"] != timer_type or row["deadline_at"] != deadline:
            return
        # Keep the durable timer row until its transition succeeds. If the
        # handler fails, retry instead of silently losing the game deadline.
        while True:
            try:
                await _handle_timeout(bot, game_id, timer_type)
                break
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception(
                    "Game timer transition failed; retrying: game_id=%s type=%s",
                    game_id,
                    timer_type,
                )
                await asyncio.sleep(15)

        # A handler may have scheduled the next phase timer. Delete only the
        # exact timer instance that fired, never the replacement row.
        await db.execute(
            """
            DELETE FROM game_timers
            WHERE game_id = ?
              AND timer_type = ?
              AND deadline_at = ?
            """,
            (game_id, timer_type, deadline),
        )
        await db.commit()
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("Game timer failed: game_id=%s type=%s", game_id, timer_type)
    finally:
        current = _tasks.get(game_id)
        if current is asyncio.current_task():
            _tasks.pop(game_id, None)


async def _notify_players(bot: Bot, game_id: int, text: str, *, voting: bool = False) -> None:
    players = await game_db.get_game_players(game_id)
    for player in players:
        if not player["is_alive"]:
            continue
        try:
            await bot.send_message(
                player["user_id"],
                text,
                reply_markup=game_main_keyboard(game_id, can_vote=voting, can_guess=False) if voting else None,
                parse_mode="HTML",
            )
        except Exception:
            logger.warning("Could not notify player %s about game %s", player["user_id"], game_id)


async def _notify_group(bot: Bot, game_id: int, text: str) -> None:
    game = await game_db.get_game(game_id)
    if game is None or game["room_id"] is None:
        return
    room = await game_db.get_room(game["room_id"])
    if room is None or not room["chat_id"]:
        return
    try:
        await bot.send_message(
            room["chat_id"],
            text,
            message_thread_id=room["topic_id"],
            parse_mode="HTML",
        )
    except Exception:
        logger.warning("Could not notify group about game %s", game_id)


async def _handle_timeout(bot: Bot, game_id: int, timer_type: str) -> None:
    game = await game_db.get_game(game_id)
    if game is None or game["status"] not in {"started", "voting"}:
        return
    manager = get_game_manager()

    if timer_type == "discussion":
        # Recover if the phase changed before the process failed while
        # scheduling the voting timer.
        if game["phase"] == "voting":
            await schedule_game_timer(bot, game_id, "voting", DEFAULT_VOTING_TIME)
            return
        if game["phase"] != "questions":
            return
        if await manager.start_voting(game_id):
            await _notify_group(bot, game_id, "⏱ Время обсуждения закончилось. Началось голосование.")
            await _notify_players(
                bot,
                game_id,
                "🗳 <b>Время обсуждения вышло!</b> Голосуй за подозреваемого или пропусти голосование.",
                voting=True,
            )
            await schedule_game_timer(bot, game_id, "voting", DEFAULT_VOTING_TIME)
        return

    if timer_type == "voting":
        # Recover if voting was resolved but scheduling the next discussion
        # timer failed before the previous task completed.
        if game["phase"] == "questions" and game["status"] == "started":
            await schedule_game_timer(bot, game_id, "discussion", DEFAULT_ROUND_TIME)
            return
        if game["phase"] != "voting":
            return
        round_number = int(game["current_round"] or 1)
        players = await game_db.get_game_players(game_id)
        votes = await game_db.get_game_votes(game_id, round_number)
        voted = {int(vote["voter_id"]) for vote in votes}
        for player in players:
            if player["is_alive"] and int(player["user_id"]) not in voted:
                await game_db.record_vote(
                    game_id=game_id,
                    voter_id=int(player["user_id"]),
                    target_id=None,
                    round_number=round_number,
                    vote_type="skip",
                )
        result = await manager.resolve_voting(game_id, round_number)
        if result.get("winner"):
            winner_text = "шпионы" if result["winner"] == "spies" else "мирные жители"
            message = f"🏆 Голосование завершено. Победили <b>{winner_text}</b>."
        elif result.get("result") == "skipped":
            message = "⏭ Голосование автоматически завершено: большинство пропустило голос."
        elif result.get("result") == "tie":
            message = "🤝 Голосование завершено вничью. Никто не выбыл."
        else:
            message = "🗳 Голосование завершено."
        await _notify_group(bot, game_id, message)
        await _notify_players(bot, game_id, message)
        updated = await game_db.get_game(game_id)
        if updated and updated["status"] == "started" and updated["phase"] == "questions":
            await schedule_game_timer(bot, game_id, "discussion", DEFAULT_ROUND_TIME)
        return

    if timer_type == "guessing":
        if game["phase"] == "questions" and game["status"] == "started":
            await schedule_game_timer(bot, game_id, "discussion", DEFAULT_ROUND_TIME)
            return
        if game["phase"] != "guessing":
            return
        await game_db.set_game_phase(game_id, "questions", "started")
        await _notify_group(bot, game_id, "⌛ Время шпиона на угадывание закончилось. Обсуждение продолжается.")
        await _notify_players(bot, game_id, "⌛ Время на угадывание закончилось. Игра продолжается.")
        await schedule_game_timer(bot, game_id, "discussion", DEFAULT_ROUND_TIME)


async def cancel_all_game_timers() -> None:
    """Cancel every in-memory timer during graceful application shutdown."""
    tasks = list(_tasks.values())
    _tasks.clear()
    for task in tasks:
        if not task.done():
            task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


async def restore_game_timers(bot: Bot) -> int:
    db = await get_connection()
    async with db.execute(
        "SELECT game_id, timer_type, deadline_at FROM game_timers ORDER BY deadline_at"
    ) as cursor:
        rows = await cursor.fetchall()
    restored = 0
    for row in rows:
        game_id = int(row["game_id"])
        game = await game_db.get_game(game_id)
        if game is None or game["status"] not in {"started", "voting"}:
            await db.execute("DELETE FROM game_timers WHERE game_id = ?", (game_id,))
            continue
        deadline = str(row["deadline_at"])
        timer_type = str(row["timer_type"])
        _tasks[game_id] = asyncio.create_task(
            _wait_until_deadline(bot, game_id, timer_type, deadline),
            name=f"spy-game-timer-{game_id}-{timer_type}",
        )
        restored += 1
    await db.commit()
    logger.info("Restored %s persistent game timers", restored)
    return restored
