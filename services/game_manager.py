from __future__ import annotations

import asyncio
import random
from typing import Any

from database import games as game_db
from services.game_logic import (
    calculate_vote_result,
    check_winner,
    get_game_summary,
)


class GameManagerError(Exception):
    pass


class GameNotFoundError(GameManagerError):
    pass


class GameStateError(GameManagerError):
    pass


class GameManager:
    def __init__(self) -> None:
        self._locks: dict[int, asyncio.Lock] = {}

    def _lock(self, game_id: int) -> asyncio.Lock:
        if game_id not in self._locks:
            self._locks[game_id] = asyncio.Lock()
        return self._locks[game_id]

    async def create_game(
        self,
        room_id: int,
        location_id: str,
        location_name: str,
        spy_count: int = 1,
    ) -> int:
        room = await game_db.get_room(room_id)
        if room is None:
            raise GameNotFoundError("Комната не найдена")
        if room["status"] != "waiting":
            raise GameStateError("Комната уже не ожидает игроков")

        players = await game_db.get_room_players(room_id)
        if len(players) < room["min_players"]:
            raise GameStateError("Недостаточно игроков")
        if spy_count < 1 or spy_count >= len(players):
            raise GameStateError("Некорректное количество шпионов")

        user_ids = [player["user_id"] for player in players]
        if len(user_ids) != len(set(user_ids)):
            raise GameStateError("В комнате обнаружены повторяющиеся игроки")

        roles = ["spy"] * spy_count
        roles += ["civilian"] * (len(players) - spy_count)
        random.SystemRandom().shuffle(roles)
        player_roles = dict(zip(user_ids, roles))

        game_id = await game_db.create_game(
            room_id=room_id,
            location_id=location_id,
            location_name=location_name,
            spy_count=spy_count,
        )

        try:
            if not await game_db.add_game_players(game_id, player_roles):
                raise GameStateError("Не удалось добавить игроков")
            if not await game_db.start_game(game_id):
                raise GameStateError("Не удалось запустить игру")
        except Exception:
            await game_db.cancel_game(game_id)
            raise

        await game_db.add_game_event(
            game_id,
            "game_started",
            event_data={
                "players_count": len(players),
                "spy_count": spy_count,
                "mode": room["game_mode"],
            },
        )
        return game_id

    async def get_game_state(self, game_id: int) -> dict[str, Any]:
        game = await game_db.get_game(game_id)
        if game is None:
            raise GameNotFoundError("Игра не найдена")

        rows = await game_db.get_game_players(game_id)
        players = [dict(row) for row in rows]
        summary = get_game_summary(players)

        public_players = [
            {
                "user_id": player["user_id"],
                "nickname": player["nickname_snapshot"],
                "is_alive": bool(player["is_alive"]),
                "is_winner": bool(player["is_winner"]),
            }
            for player in players
        ]

        return {
            "game_id": game_id,
            "status": game["status"],
            "phase": game["phase"],
            "mode": game["game_mode"],
            "players": public_players,
            "summary": summary,
            "winner": game["winner"],
        }

    async def get_private_role(
        self,
        game_id: int,
        user_id: int,
    ) -> dict[str, Any] | None:
        rows = await game_db.get_game_players(game_id)
        for row in rows:
            player = dict(row)
            if player["user_id"] == user_id:
                return {
                    "role": player["role"],
                    "is_alive": bool(player["is_alive"]),
                    "spy_guesses_used": player["spy_guesses_used"],
                }
        return None

    async def get_game_state_for_player(
        self,
        user_id: int,
    ) -> dict[str, Any] | None:
        game = await game_db.get_player_game(user_id)
        if game is None:
            return None

        state = await self.get_game_state(game["id"])
        role = await self.get_private_role(game["id"], user_id)
        if role is None:
            return None

        state["role"] = role["role"]
        state["is_alive"] = role["is_alive"]
        state["spy_guesses_used"] = role["spy_guesses_used"]

        if role["role"] == "civilian":
            state["location"] = game["location_name"]

        return state

    async def start_voting(self, game_id: int) -> bool:
        game = await game_db.get_game(game_id)
        if game is None:
            raise GameNotFoundError("Игра не найдена")
        if game["status"] == "voting" and game["phase"] == "voting":
            return True
        if game["status"] != "started" or game["phase"] != "questions":
            return False

        return await game_db.set_game_phase(
            game_id, "voting", "voting"
        )

    async def submit_vote(
        self,
        game_id: int,
        voter_id: int,
        target_id: int | None,
        vote_type: str = "player",
        round_number: int | None = None,
    ) -> dict[str, Any]:
        async with self._lock(game_id):
            game = await game_db.get_game(game_id)
            if game is None:
                raise GameNotFoundError("Игра не найдена")
            if game["phase"] != "voting":
                raise GameStateError("Сейчас голосование не проводится")
            round_number = int(game["current_round"] or 1) if round_number is None else round_number

            role = await self.get_private_role(game_id, voter_id)
            if role is None or not role["is_alive"]:
                raise GameStateError("Ты не можешь голосовать в этой игре")

            if target_id == voter_id:
                raise GameStateError("Нельзя голосовать против себя")

            accepted = await game_db.record_vote(
                game_id=game_id,
                voter_id=voter_id,
                target_id=target_id,
                round_number=round_number,
                vote_type=vote_type,
            )
            if not accepted:
                raise GameStateError(
                    "Голос уже отправлен или выбранный игрок недоступен"
                )

            players = [
                dict(row)
                for row in await game_db.get_game_players(game_id)
            ]
            votes = [
                dict(row)
                for row in await game_db.get_game_votes(
                    game_id, round_number
                )
            ]
            alive_count = sum(
                bool(player["is_alive"]) for player in players
            )

            if len(votes) < alive_count:
                return {
                    "accepted": True,
                    "resolved": False,
                    "result": None,
                }

            result = await self._resolve_voting_locked(
                game_id, round_number
            )
            return {
                "accepted": True,
                "resolved": True,
                "result": result,
            }

    async def resolve_voting(
        self,
        game_id: int,
        round_number: int | None = None,
    ) -> dict[str, Any]:
        """Resolve a round under the same per-game lock as player votes."""
        async with self._lock(game_id):
            return await self._resolve_voting_locked(game_id, round_number)

    async def _resolve_voting_locked(
        self,
        game_id: int,
        round_number: int | None = None,
    ) -> dict[str, Any]:
        game = await game_db.get_game(game_id)
        if game is None:
            raise GameNotFoundError("Игра не найдена")
        if game["phase"] != "voting":
            raise GameStateError("Сейчас голосование не проводится")
        round_number = int(game["current_round"] or 1) if round_number is None else round_number

        players = [
            dict(row)
            for row in await game_db.get_game_players(game_id)
        ]
        votes = [
            dict(row)
            for row in await game_db.get_game_votes(
                game_id, round_number
            )
        ]

        result = calculate_vote_result(players, votes)

        if result.skipped:
            await game_db.add_game_event(
                game_id,
                "voting_skipped",
                event_data={"votes_count": result.votes_count},
            )
            await game_db.set_game_phase(
                game_id, "questions", "started"
            )
            await game_db.advance_game_round(game_id)
            return {
                "result": "skipped",
                "eliminated": [],
                "winner": None,
            }

        if result.tied:
            await game_db.add_game_event(
                game_id,
                "voting_tie",
                event_data={"votes_count": result.votes_count},
            )
            await game_db.set_game_phase(
                game_id, "questions", "started"
            )
            await game_db.advance_game_round(game_id)
            return {
                "result": "tie",
                "eliminated": [],
                "winner": None,
            }

        eliminated = []
        if result.winner_id is not None:
            success = await game_db.eliminate_game_player(
                game_id, result.winner_id
            )
            if success:
                eliminated.append(result.winner_id)
                await game_db.add_game_event(
                    game_id,
                    "player_eliminated",
                    user_id=result.winner_id,
                )

        updated = [
            dict(row)
            for row in await game_db.get_game_players(game_id)
        ]
        winner_result = check_winner(updated)

        if winner_result.winner:
            await game_db.finish_game(
                game_id, winner_result.winner
            )
        else:
            await game_db.set_game_phase(
                game_id, "questions", "started"
            )
            await game_db.advance_game_round(game_id)

        return {
            "result": "completed",
            "eliminated": eliminated,
            "winner": winner_result.winner,
            "reason": winner_result.reason,
        }

    async def start_spy_guessing(self, game_id: int) -> bool:
        game = await game_db.get_game(game_id)
        if game is None:
            raise GameNotFoundError("Игра не найдена")
        if game["status"] != "started":
            return False
        if game["phase"] == "guessing":
            return True
        if game["phase"] != "questions":
            return False

        return await game_db.set_game_phase(game_id, "guessing")

    async def submit_spy_guess(
        self,
        game_id: int,
        user_id: int,
        guess: str,
        max_attempts: int = 2,
    ) -> dict[str, Any]:
        game = await game_db.get_game(game_id)
        if game is None:
            raise GameNotFoundError("Игра не найдена")
        if game["phase"] != "guessing":
            raise GameStateError("Сейчас нельзя угадывать локацию")

        role = await self.get_private_role(game_id, user_id)
        if role is None or role["role"] != "spy":
            raise GameStateError("Только шпион может угадывать локацию")
        if not role["is_alive"]:
            raise GameStateError("Выбывший игрок не может угадывать")

        guesses_used = await game_db.record_spy_guess(
            game_id, user_id, max_attempts
        )
        if guesses_used is None:
            raise GameStateError("Попытки угадывания закончились")

        from services.game_logic import get_spy_guess_result

        result = get_spy_guess_result(
            guess=guess,
            location_name=game["location_name"],
            guesses_used=guesses_used - 1,
            max_attempts=max_attempts,
        )

        if result["correct"]:
            await game_db.add_game_event(
                game_id,
                "spy_guessed_location",
                user_id=user_id,
                is_private=True,
            )
            await game_db.finish_game(game_id, "spies")
            result["winner"] = "spies"
            return result

        await game_db.add_game_event(
            game_id,
            "spy_wrong_guess",
            user_id=user_id,
            event_data={"attempts_left": result["attempts_left"]},
            is_private=True,
        )
        if result["attempts_left"] <= 0:
            await game_db.set_game_phase(game_id, "questions", "started")
            await game_db.add_game_event(
                game_id,
                "spy_guessing_failed",
                user_id=user_id,
            )
        result["winner"] = None
        return result

    async def finish(self, game_id: int, winner: str) -> bool:
        game = await game_db.get_game(game_id)
        if game is None:
            raise GameNotFoundError("Игра не найдена")
        if winner not in {"spies", "civilians", "draw"}:
            raise ValueError("Некорректный победитель")
        return await game_db.finish_game(game_id, winner)

    async def cancel(self, game_id: int) -> bool:
        game = await game_db.get_game(game_id)
        if game is None:
            raise GameNotFoundError("Игра не найдена")
        return await game_db.cancel_game(game_id)


game_manager = GameManager()


def get_game_manager() -> GameManager:
    """Возвращает единый экземпляр менеджера игр."""
    return game_manager
