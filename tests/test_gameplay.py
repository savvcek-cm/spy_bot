from __future__ import annotations

import asyncio
import tempfile
from datetime import datetime, timedelta, timezone
import unittest
from pathlib import Path

import config
from aiogram.types import User

from database import games as game_db
from database.connection import close_db, get_connection, init_db
from database.users import (
    get_user,
    register_user,
    set_user_blocked,
    update_nickname,
)
from services.game_logic import (
    calculate_skip_threshold,
    calculate_vote_result,
    check_winner,
    get_spy_guess_result,
)
from services.game_manager import GameManager
from services.game_timers import cancel_all_game_timers, restore_game_timers


class GameLogicTests(unittest.TestCase):
    def test_vote_result_eliminates_unique_leader(self) -> None:
        players = [
            {"user_id": 1, "role": "spy", "is_alive": 1},
            {"user_id": 2, "role": "civilian", "is_alive": 1},
            {"user_id": 3, "role": "civilian", "is_alive": 1},
        ]
        votes = [
            {"voter_id": 1, "target_id": 2, "vote_type": "player"},
            {"voter_id": 2, "target_id": 1, "vote_type": "player"},
            {"voter_id": 3, "target_id": 1, "vote_type": "player"},
        ]

        result = calculate_vote_result(players, votes)

        self.assertEqual(result.winner_id, 1)
        self.assertEqual(result.eliminated, (1,))
        self.assertFalse(result.tied)
        self.assertFalse(result.skipped)

    def test_skip_requires_strict_majority(self) -> None:
        self.assertEqual(calculate_skip_threshold(3), 2)
        self.assertEqual(calculate_skip_threshold(5), 3)
        self.assertEqual(calculate_skip_threshold(10), 6)

        players = [
            {"user_id": user_id, "role": "civilian", "is_alive": 1}
            for user_id in range(1, 6)
        ]
        votes = [
            {"voter_id": user_id, "target_id": None, "vote_type": "skip"}
            for user_id in (1, 2)
        ]

        result = calculate_vote_result(players, votes)
        self.assertFalse(result.skipped)

    def test_spy_guess_attempts_are_bounded(self) -> None:
        first = get_spy_guess_result("  аэропорт ", "Аэропорт", 0, 2)
        second = get_spy_guess_result("вокзал", "Аэропорт", 1, 2)
        exhausted = get_spy_guess_result("аэропорт", "Аэропорт", 2, 2)

        self.assertTrue(first["correct"])
        self.assertEqual(second["attempts_left"], 0)
        self.assertFalse(exhausted["valid"])

    def test_winner_conditions(self) -> None:
        civilians_win = check_winner([
            {"user_id": 1, "role": "civilian", "is_alive": 1},
            {"user_id": 2, "role": "civilian", "is_alive": 1},
        ])
        spies_win = check_winner([
            {"user_id": 1, "role": "spy", "is_alive": 1},
            {"user_id": 2, "role": "civilian", "is_alive": 1},
        ])

        self.assertEqual(civilians_win.winner, "civilians")
        self.assertEqual(spies_win.winner, "spies")


class DatabaseAndGameplayTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="spy-bot-tests-")
        config.DATABASE_PATH = Path(self.temp_dir.name) / "spy_bot_test.sqlite3"
        await init_db()
        self.manager = GameManager()

    async def asyncTearDown(self) -> None:
        await close_db()
        self.temp_dir.cleanup()

    async def _register_players(self, user_ids: list[int]) -> None:
        for user_id in user_ids:
            await register_user(
                User(
                    id=user_id,
                    is_bot=False,
                    first_name=f"Player {user_id}",
                    username=f"player_{user_id}",
                    language_code="ru",
                )
            )

    async def _create_game(self, player_count: int) -> tuple[int, list[int]]:
        user_ids = list(range(1_000_000 + player_count * 100, 1_000_000 + player_count * 100 + player_count))
        await self._register_players(user_ids)

        room = await game_db.create_room(
            owner_id=user_ids[0],
            title=f"Test room for {player_count}",
            max_players=player_count,
            min_players=3,
        )
        for user_id in user_ids[1:]:
            joined = await game_db.join_room(room["id"], user_id)
            self.assertTrue(joined, f"Player {user_id} failed to join")

        game_id = await self.manager.create_game(
            room_id=room["id"],
            location_id="airport",
            location_name="Аэропорт",
            spy_count=1,
        )
        return game_id, user_ids

    async def test_game_creation_for_3_5_and_10_players(self) -> None:
        for player_count in (3, 5, 10):
            with self.subTest(player_count=player_count):
                game_id, user_ids = await self._create_game(player_count)
                players = await game_db.get_game_players(game_id)

                self.assertEqual(len(players), player_count)
                self.assertEqual({row["user_id"] for row in players}, set(user_ids))
                self.assertEqual(sum(row["role"] == "spy" for row in players), 1)
                self.assertEqual(sum(row["role"] == "civilian" for row in players), player_count - 1)

                game = await game_db.get_game(game_id)
                self.assertEqual(game["status"], "started")

    async def test_voting_finishes_game_and_records_winner(self) -> None:
        game_id, _ = await self._create_game(3)
        players = [dict(row) for row in await game_db.get_game_players(game_id)]
        spy_id = next(player["user_id"] for player in players if player["role"] == "spy")
        civilian_ids = [player["user_id"] for player in players if player["role"] == "civilian"]

        self.assertTrue(await self.manager.start_voting(game_id))

        submissions = [
            (civilian_ids[0], spy_id),
            (civilian_ids[1], spy_id),
            (spy_id, civilian_ids[0]),
        ]
        results = []
        for voter_id, target_id in submissions:
            results.append(await self.manager.submit_vote(game_id, voter_id, target_id))

        self.assertTrue(results[-1]["resolved"])
        game = await game_db.get_game(game_id)
        self.assertEqual(game["status"], "finished")
        self.assertEqual(game["winner"], "civilians")

    async def test_user_create_update_block_and_delete(self) -> None:
        user_id = 2_000_001
        await self._register_players([user_id])

        user = await get_user(user_id)
        self.assertIsNotNone(user)

        self.assertTrue(await update_nickname(user_id, "ТестИгрок"))
        self.assertTrue(await set_user_blocked(user_id, True))
        blocked = await get_user(user_id)
        self.assertEqual(blocked["is_blocked"], 1)

        db = await get_connection()
        await db.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
        await db.commit()
        self.assertIsNone(await get_user(user_id))

    async def test_persistent_game_timer_is_restored_after_restart(self) -> None:
        game_id, _ = await self._create_game(3)
        deadline = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
        db = await get_connection()
        await db.execute(
            """
            INSERT INTO game_timers (game_id, timer_type, deadline_at)
            VALUES (?, 'discussion', ?)
            """,
            (game_id, deadline),
        )
        await db.commit()

        restored = await restore_game_timers(None)
        self.assertEqual(restored, 1)

        from services import game_timers
        self.assertIn(game_id, game_timers._tasks)

        await cancel_all_game_timers()

        async with db.execute(
            "SELECT deadline_at FROM game_timers WHERE game_id = ?",
            (game_id,),
        ) as cursor:
            row = await cursor.fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["deadline_at"], deadline)

    async def test_database_connections_are_isolated_per_task(self) -> None:
        parent_connection = await get_connection()

        async def open_child_connection():
            return await get_connection()

        child_connection = await asyncio.create_task(open_child_connection())
        self.assertIsNot(parent_connection, child_connection)

        await parent_connection.execute(
            "INSERT INTO users (user_id, username, first_name, display_name) "
            "VALUES (?, ?, ?, ?)",
            (4_000_001, "parent", "Parent", "Parent"),
        )
        await parent_connection.commit()

        async with child_connection.execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (4_000_001,),
        ) as cursor:
            row = await cursor.fetchone()
        self.assertIsNotNone(row)

    async def test_blocked_user_cannot_join_room(self) -> None:
        owner_id, blocked_id = 3_000_001, 3_000_002
        await self._register_players([owner_id, blocked_id])
        room = await game_db.create_room(owner_id=owner_id, max_players=3, min_players=3)

        self.assertTrue(await set_user_blocked(blocked_id, True))
        self.assertFalse(await game_db.join_room(room["id"], blocked_id))


if __name__ == "__main__":
    unittest.main()
