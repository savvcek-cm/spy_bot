from __future__ import annotations

import json
import secrets
import string
from datetime import datetime, timezone
from typing import Any

from database.connection import get_connection


ROOM_CODE_LENGTH = 6
ROOM_CODE_ALPHABET = string.ascii_uppercase + string.digits

ROOM_TYPES = {"public", "private"}
ROOM_STATUSES = {"waiting", "playing", "finished", "closed"}
GAME_MODES = {"classic", "double_spy", "quick", "chaos"}
GAME_STATUSES = {"created", "started", "voting", "finished", "cancelled"}
GAME_PHASES = {"waiting", "questions", "voting", "guessing", "finished"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_user_id(user_id: int) -> None:
    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("Invalid user ID")


def _validate_room_limits(min_players: int, max_players: int) -> None:
    if not 3 <= min_players <= 20:
        raise ValueError("Minimum players must be between 3 and 20")

    if not min_players <= max_players <= 20:
        raise ValueError("Invalid maximum players")


def _generate_room_code() -> str:
    return "".join(
        secrets.choice(ROOM_CODE_ALPHABET)
        for _ in range(ROOM_CODE_LENGTH)
    )


async def create_room(
    owner_id: int,
    room_type: str = "public",
    title: str | None = None,
    max_players: int = 8,
    min_players: int = 3,
    game_mode: str = "classic",
    settings: dict[str, Any] | None = None,
    chat_id: int | None = None,
    topic_id: int | None = None,
) -> dict[str, Any]:
    _validate_user_id(owner_id)
    _validate_room_limits(min_players, max_players)

    if room_type not in ROOM_TYPES:
        raise ValueError("Invalid room type")

    if game_mode not in GAME_MODES:
        raise ValueError("Invalid game mode")

    if settings is not None and not isinstance(settings, dict):
        raise ValueError("Settings must be a dictionary")

    db = await get_connection()

    for _ in range(10):
        room_code = _generate_room_code()

        try:
            cursor = await db.execute(
                """
                INSERT INTO rooms (
                    room_code,
                    owner_id,
                    title,
                    room_type,
                    max_players,
                    min_players,
                    game_mode,
                    settings,
                    chat_id,
                    topic_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    room_code,
                    owner_id,
                    title,
                    room_type,
                    max_players,
                    min_players,
                    game_mode,
                    json.dumps(
                        settings or {},
                        ensure_ascii=False,
                    ),
                    chat_id,
                    topic_id,
                ),
            )

            room_id = cursor.lastrowid
            await db.execute(
                "UPDATE rooms SET last_activity_at = ? WHERE id = ?",
                (_now(), room_id),
            )

            await db.execute(
                """
                INSERT INTO room_players (
                    room_id,
                    user_id,
                    is_ready
                )
                VALUES (?, ?, 1)
                """,
                (room_id, owner_id),
            )

            await db.commit()

            return await get_room(room_id)

        except Exception as error:
            await db.rollback()

            if "UNIQUE constraint failed: rooms.room_code" in str(error):
                continue

            raise

    raise RuntimeError("Could not generate a unique room code")


async def get_room(room_id: int):
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM rooms
        WHERE id = ?
        """,
        (room_id,),
    ) as cursor:
        return await cursor.fetchone()


async def get_room_by_code(room_code: str):
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM rooms
        WHERE room_code = ?
        """,
        (room_code.strip().upper(),),
    ) as cursor:
        return await cursor.fetchone()


async def get_room_players(room_id: int):
    db = await get_connection()

    async with db.execute(
        """
        SELECT
            rp.*,
            u.username,
            u.display_name,
            p.nickname
        FROM room_players AS rp
        JOIN users AS u ON u.user_id = rp.user_id
        LEFT JOIN user_profiles AS p ON p.user_id = rp.user_id
        WHERE rp.room_id = ?
        ORDER BY rp.joined_at ASC
        """,
        (room_id,),
    ) as cursor:
        return await cursor.fetchall()


async def get_player_room(user_id: int):
    _validate_user_id(user_id)

    db = await get_connection()

    async with db.execute(
        """
        SELECT r.*
        FROM rooms AS r
        JOIN room_players AS rp ON rp.room_id = r.id
        WHERE rp.user_id = ?
          AND r.status IN ('waiting', 'playing')
        ORDER BY r.created_at DESC
        LIMIT 1
        """,
        (user_id,),
    ) as cursor:
        return await cursor.fetchone()


async def list_public_rooms(limit: int = 20):
    limit = max(1, min(limit, 100))

    db = await get_connection()

    async with db.execute(
        """
        SELECT
            r.*,
            COUNT(rp.id) AS players_count
        FROM rooms AS r
        LEFT JOIN room_players AS rp ON rp.room_id = r.id
        WHERE r.room_type = 'public'
          AND r.status = 'waiting'
          AND r.is_locked = 0
        GROUP BY r.id
        HAVING players_count < r.max_players
        ORDER BY r.created_at DESC
        LIMIT ?
        """,
        (limit,),
    ) as cursor:
        return await cursor.fetchall()


async def join_room(room_id: int, user_id: int) -> bool:
    _validate_user_id(user_id)

    db = await get_connection()

    cursor = await db.execute(
        """
        INSERT INTO room_players (room_id, user_id)
        SELECT r.id, ?
        FROM rooms AS r
        WHERE r.id = ?
          AND r.status = 'waiting'
          AND r.is_locked = 0
          AND (
              SELECT COUNT(*)
              FROM room_players
              WHERE room_id = r.id
          ) < r.max_players
          AND NOT EXISTS (
              SELECT 1
              FROM room_players
              WHERE room_id = r.id
                AND user_id = ?
          )
          AND EXISTS (
              SELECT 1
              FROM users
              WHERE user_id = ?
                AND is_blocked = 0
                AND is_banned = 0
          )
        """,
        (user_id, room_id, user_id, user_id),
    )

    if cursor.rowcount > 0:
        await db.execute(
            "UPDATE rooms SET last_activity_at = ? WHERE id = ?",
            (_now(), room_id),
        )
    await db.commit()
    return cursor.rowcount > 0


async def leave_room(room_id: int, user_id: int) -> bool:
    _validate_user_id(user_id)

    db = await get_connection()

    async with db.execute(
        """
        SELECT owner_id, status
        FROM rooms
        WHERE id = ?
        """,
        (room_id,),
    ) as cursor:
        room = await cursor.fetchone()

    if room is None or room["status"] != "waiting":
        return False

    if room["owner_id"] == user_id:
        return False

    cursor = await db.execute(
        """
        DELETE FROM room_players
        WHERE room_id = ?
          AND user_id = ?
        """,
        (room_id, user_id),
    )

    if cursor.rowcount > 0:
        await db.execute(
            "UPDATE rooms SET last_activity_at = ? WHERE id = ?",
            (_now(), room_id),
        )
    await db.commit()
    return cursor.rowcount > 0


async def set_player_ready(
    room_id: int,
    user_id: int,
    is_ready: bool,
) -> bool:
    _validate_user_id(user_id)

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE room_players
        SET is_ready = ?
        WHERE room_id = ?
          AND user_id = ?
          AND EXISTS (
              SELECT 1
              FROM rooms
              WHERE id = ?
                AND status = 'waiting'
          )
        """,
        (int(is_ready), room_id, user_id, room_id),
    )

    if cursor.rowcount > 0:
        await db.execute(
            "UPDATE rooms SET last_activity_at = ? WHERE id = ?",
            (_now(), room_id),
        )
    await db.commit()
    return cursor.rowcount > 0


async def set_room_locked(
    room_id: int,
    owner_id: int,
    is_locked: bool,
) -> bool:
    _validate_user_id(owner_id)

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE rooms
        SET is_locked = ?
        WHERE id = ?
          AND owner_id = ?
          AND status = 'waiting'
        """,
        (int(is_locked), room_id, owner_id),
    )

    await db.commit()
    return cursor.rowcount > 0


async def update_room_settings(
    room_id: int,
    owner_id: int,
    *,
    title: str | None = None,
    max_players: int | None = None,
    min_players: int | None = None,
    game_mode: str | None = None,
    settings: dict[str, Any] | None = None,
) -> bool:
    _validate_user_id(owner_id)

    db = await get_connection()

    room = await get_room(room_id)

    if room is None:
        return False

    if room["owner_id"] != owner_id or room["status"] != "waiting":
        return False

    new_min = min_players if min_players is not None else room["min_players"]
    new_max = max_players if max_players is not None else room["max_players"]

    _validate_room_limits(new_min, new_max)

    if game_mode is not None and game_mode not in GAME_MODES:
        raise ValueError("Invalid game mode")

    if settings is not None and not isinstance(settings, dict):
        raise ValueError("Settings must be a dictionary")

    if new_max < len(await get_room_players(room_id)):
        raise ValueError("Maximum players is below current player count")

    cursor = await db.execute(
        """
        UPDATE rooms
        SET title = ?,
            min_players = ?,
            max_players = ?,
            game_mode = ?,
            settings = ?
        WHERE id = ?
          AND owner_id = ?
          AND status = 'waiting'
        """,
        (
            title if title is not None else room["title"],
            new_min,
            new_max,
            game_mode or room["game_mode"],
            json.dumps(settings, ensure_ascii=False)
            if settings is not None
            else room["settings"],
            room_id,
            owner_id,
        ),
    )

    await db.commit()
    return cursor.rowcount > 0


async def transfer_room_owner(
    room_id: int,
    owner_id: int,
    new_owner_id: int,
) -> bool:
    _validate_user_id(owner_id)
    _validate_user_id(new_owner_id)

    if owner_id == new_owner_id:
        return False

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE rooms
        SET owner_id = ?
        WHERE id = ?
          AND owner_id = ?
          AND status = 'waiting'
          AND EXISTS (
              SELECT 1
              FROM room_players
              WHERE room_id = ?
                AND user_id = ?
          )
        """,
        (new_owner_id, room_id, owner_id, room_id, new_owner_id),
    )

    if cursor.rowcount:
        await db.execute(
            """
            UPDATE room_players
            SET is_ready = 1
            WHERE room_id = ?
              AND user_id = ?
            """,
            (room_id, new_owner_id),
        )

    await db.commit()
    return cursor.rowcount > 0


async def remove_room_player(
    room_id: int,
    owner_id: int,
    target_user_id: int,
) -> bool:
    _validate_user_id(owner_id)
    _validate_user_id(target_user_id)

    db = await get_connection()

    cursor = await db.execute(
        """
        DELETE FROM room_players
        WHERE room_id = ?
          AND user_id = ?
          AND user_id != ?
          AND EXISTS (
              SELECT 1
              FROM rooms
              WHERE id = ?
                AND owner_id = ?
                AND status = 'waiting'
          )
        """,
        (room_id, target_user_id, owner_id, room_id, owner_id),
    )

    await db.commit()
    return cursor.rowcount > 0


async def close_room(room_id: int, owner_id: int) -> bool:
    _validate_user_id(owner_id)

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE rooms
        SET status = 'closed',
            is_locked = 1
        WHERE id = ?
          AND owner_id = ?
          AND status = 'waiting'
        """,
        (room_id, owner_id),
    )

    await db.commit()
    return cursor.rowcount > 0


async def close_idle_rooms(idle_minutes: int = 15) -> list[int]:
    """Close waiting rooms with no participant/ready activity for the timeout."""
    idle_minutes = max(1, min(int(idle_minutes), 24 * 60))
    db = await get_connection()

    async with db.execute(
        """
        SELECT id
        FROM rooms
        WHERE status = 'waiting'
          AND last_activity_at IS NOT NULL
          AND julianday(last_activity_at) <= julianday('now', ?)
        """,
        (f"-{idle_minutes} minutes",),
    ) as cursor:
        rows = await cursor.fetchall()

    room_ids = [int(row["id"]) for row in rows]
    if not room_ids:
        return []

    placeholders = ",".join("?" for _ in room_ids)
    await db.execute(
        f"""
        UPDATE rooms
        SET status = 'closed',
            is_locked = 1
        WHERE status = 'waiting'
          AND id IN ({placeholders})
        """,
        room_ids,
    )
    await db.commit()
    return room_ids


async def create_game(
    room_id: int,
    location_id: str,
    location_name: str,
    spy_count: int = 1,
) -> int:
    if not location_id or not location_name:
        raise ValueError("Location is required")

    if spy_count < 1:
        raise ValueError("Spy count must be positive")

    db = await get_connection()

    room = await get_room(room_id)

    if room is None or room["status"] != "waiting":
        raise ValueError("Room is not available")

    players = await get_room_players(room_id)

    if len(players) < room["min_players"]:
        raise ValueError("Not enough players")

    if spy_count >= len(players):
        raise ValueError("There must be at least one civilian")

    cursor = await db.execute(
        """
        INSERT INTO games (
            room_id,
            game_mode,
            location_id,
            location_name,
            spy_count
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            room_id,
            room["game_mode"],
            location_id,
            location_name,
            spy_count,
        ),
    )

    game_id = cursor.lastrowid

    await db.execute(
        """
        UPDATE rooms
        SET status = 'playing',
            is_locked = 1,
            started_at = ?
        WHERE id = ?
          AND status = 'waiting'
        """,
        (_now(), room_id),
    )

    await db.commit()
    return game_id


async def add_game_players(
    game_id: int,
    player_roles: dict[int, str],
) -> bool:
    if not player_roles:
        raise ValueError("Player roles cannot be empty")

    if any(role not in {"spy", "civilian"} for role in player_roles.values()):
        raise ValueError("Invalid player role")

    if sum(role == "spy" for role in player_roles.values()) < 1:
        raise ValueError("At least one spy is required")

    if sum(role == "civilian" for role in player_roles.values()) < 1:
        raise ValueError("At least one civilian is required")

    db = await get_connection()

    async with db.execute(
        """
        SELECT status, room_id
        FROM games
        WHERE id = ?
        """,
        (game_id,),
    ) as cursor:
        game = await cursor.fetchone()

    if game is None or game["status"] != "created":
        return False

    if game["room_id"] is None:
        return False

    room_players = await get_room_players(game["room_id"])
    room_user_ids = {player["user_id"] for player in room_players}

    if set(player_roles) != room_user_ids:
        raise ValueError("Roles must be assigned to every room player")

    await db.executemany(
        """
        INSERT INTO game_players (
            game_id,
            user_id,
            nickname_snapshot,
            role
        )
        SELECT ?, u.user_id,
               COALESCE(p.nickname, u.display_name, u.username),
               ?
        FROM users AS u
        LEFT JOIN user_profiles AS p ON p.user_id = u.user_id
        WHERE u.user_id = ?
        """,
        [
            (game_id, role, user_id)
            for user_id, role in player_roles.items()
        ],
    )

    await db.commit()
    return True


async def start_game(game_id: int) -> bool:
    db = await get_connection()

    async with db.execute(
        """
        SELECT g.status, g.room_id, r.min_players
        FROM games AS g
        LEFT JOIN rooms AS r ON r.id = g.room_id
        WHERE g.id = ?
        """,
        (game_id,),
    ) as cursor:
        game = await cursor.fetchone()

    if game is None or game["status"] != "created":
        return False

    async with db.execute(
        """
        SELECT COUNT(*) AS total
        FROM game_players
        WHERE game_id = ?
        """,
        (game_id,),
    ) as cursor:
        count = await cursor.fetchone()

    if count["total"] < (game["min_players"] or 3):
        return False

    cursor = await db.execute(
        """
        UPDATE games
        SET status = 'started',
            phase = 'questions',
            started_at = ?
        WHERE id = ?
          AND status = 'created'
        """,
        (_now(), game_id),
    )

    await db.commit()
    return cursor.rowcount > 0


async def get_game(game_id: int):
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM games
        WHERE id = ?
        """,
        (game_id,),
    ) as cursor:
        return await cursor.fetchone()


async def get_game_players(game_id: int):
    db = await get_connection()

    async with db.execute(
        """
        SELECT
            gp.*,
            u.username,
            u.display_name
        FROM game_players AS gp
        JOIN users AS u ON u.user_id = gp.user_id
        WHERE gp.game_id = ?
        ORDER BY gp.joined_at ASC
        """,
        (game_id,),
    ) as cursor:
        return await cursor.fetchall()


async def get_player_game(user_id: int):
    _validate_user_id(user_id)

    db = await get_connection()

    async with db.execute(
        """
        SELECT g.*
        FROM games AS g
        JOIN game_players AS gp ON gp.game_id = g.id
        WHERE gp.user_id = ?
          AND g.status IN ('created', 'started', 'voting')
        ORDER BY g.created_at DESC
        LIMIT 1
        """,
        (user_id,),
    ) as cursor:
        return await cursor.fetchone()


async def set_game_phase(
    game_id: int,
    phase: str,
    status: str | None = None,
) -> bool:
    if phase not in GAME_PHASES:
        raise ValueError("Invalid game phase")

    if status is not None and status not in GAME_STATUSES:
        raise ValueError("Invalid game status")

    db = await get_connection()

    if status is None:
        cursor = await db.execute(
            """
            UPDATE games
            SET phase = ?
            WHERE id = ?
              AND status IN ('started', 'voting')
            """,
            (phase, game_id),
        )
    else:
        cursor = await db.execute(
            """
            UPDATE games
            SET phase = ?,
                status = ?
            WHERE id = ?
              AND status IN ('started', 'voting')
            """,
            (phase, status, game_id),
        )

    await db.commit()
    return cursor.rowcount > 0


async def add_game_event(
    game_id: int,
    event_type: str,
    user_id: int | None = None,
    event_data: dict[str, Any] | None = None,
    is_private: bool = False,
) -> int:
    if not event_type or len(event_type) > 64:
        raise ValueError("Invalid event type")

    db = await get_connection()

    cursor = await db.execute(
        """
        INSERT INTO game_events (
            game_id,
            user_id,
            event_type,
            event_data,
            is_private
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            game_id,
            user_id,
            event_type,
            json.dumps(event_data, ensure_ascii=False)
            if event_data is not None
            else None,
            int(is_private),
        ),
    )

    await db.commit()
    return cursor.lastrowid


async def record_vote(
    game_id: int,
    voter_id: int,
    target_id: int | None,
    round_number: int = 1,
    vote_type: str = "player",
) -> bool:
    _validate_user_id(voter_id)

    if vote_type not in {"player", "skip"}:
        raise ValueError("Invalid vote type")

    if vote_type == "player" and target_id is None:
        raise ValueError("Target is required")

    if vote_type == "skip" and target_id is not None:
        raise ValueError("Skip vote cannot have a target")

    if target_id is not None:
        _validate_user_id(target_id)

    db = await get_connection()

    async with db.execute(
        """
        SELECT status, phase
        FROM games
        WHERE id = ?
        """,
        (game_id,),
    ) as cursor:
        game = await cursor.fetchone()

    if game is None or game["status"] not in {"started", "voting"}:
        return False

    if game["phase"] != "voting":
        return False

    async with db.execute(
        """
        SELECT user_id
        FROM game_players
        WHERE game_id = ?
          AND user_id = ?
          AND is_alive = 1
        """,
        (game_id, voter_id),
    ) as cursor:
        voter = await cursor.fetchone()

    if voter is None:
        return False

    if target_id is not None:
        async with db.execute(
            """
            SELECT user_id
            FROM game_players
            WHERE game_id = ?
              AND user_id = ?
              AND is_alive = 1
            """,
            (game_id, target_id),
        ) as cursor:
            target = await cursor.fetchone()

        if target is None:
            return False

    try:
        await db.execute(
            """
            INSERT INTO game_votes (
                game_id,
                voter_id,
                target_id,
                vote_type,
                round_number
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                game_id,
                voter_id,
                target_id,
                vote_type,
                round_number,
            ),
        )

        await db.commit()
        return True

    except Exception as error:
        await db.rollback()

        if "UNIQUE constraint failed" in str(error):
            return False

        raise


async def get_game_votes(game_id: int, round_number: int = 1):
    db = await get_connection()

    async with db.execute(
        """
        SELECT
            voter_id,
            target_id,
            vote_type,
            round_number,
            created_at
        FROM game_votes
        WHERE game_id = ?
          AND round_number = ?
        ORDER BY created_at ASC
        """,
        (game_id, round_number),
    ) as cursor:
        return await cursor.fetchall()


async def eliminate_game_player(
    game_id: int,
    user_id: int,
) -> bool:
    _validate_user_id(user_id)

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE game_players
        SET is_alive = 0
        WHERE game_id = ?
          AND user_id = ?
          AND is_alive = 1
          AND EXISTS (
              SELECT 1
              FROM games
              WHERE id = ?
                AND status IN ('started', 'voting')
          )
        """,
        (game_id, user_id, game_id),
    )

    await db.commit()
    return cursor.rowcount > 0


async def record_spy_guess(
    game_id: int,
    user_id: int,
    max_attempts: int = 2,
) -> int | None:
    _validate_user_id(user_id)

    if max_attempts < 1:
        raise ValueError("Maximum attempts must be positive")

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE game_players
        SET spy_guesses_used = spy_guesses_used + 1
        WHERE game_id = ?
          AND user_id = ?
          AND role = 'spy'
          AND is_alive = 1
          AND spy_guesses_used < ?
          AND EXISTS (
              SELECT 1
              FROM games
              WHERE id = ?
                AND status = 'started'
                AND phase = 'guessing'
          )
        """,
        (game_id, user_id, max_attempts, game_id),
    )

    await db.commit()

    if cursor.rowcount == 0:
        return None

    async with db.execute(
        """
        SELECT spy_guesses_used
        FROM game_players
        WHERE game_id = ?
          AND user_id = ?
        """,
        (game_id, user_id),
    ) as result:
        row = await result.fetchone()

    return row["spy_guesses_used"] if row else None


async def finish_game(
    game_id: int,
    winner: str,
) -> bool:
    if winner not in {"spies", "civilians", "draw"}:
        raise ValueError("Invalid winner")

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE games
        SET status = 'finished',
            phase = 'finished',
            winner = ?,
            finished_at = ?
        WHERE id = ?
          AND status IN ('created', 'started', 'voting')
        """,
        (winner, _now(), game_id),
    )

    if cursor.rowcount == 0:
        await db.commit()
        return False

    await db.execute(
        """
        UPDATE rooms
        SET status = 'finished',
            finished_at = ?
        WHERE id = (
            SELECT room_id
            FROM games
            WHERE id = ?
        )
        """,
        (_now(), game_id),
    )

    await db.execute(
        """
        UPDATE game_players
        SET is_winner = CASE
            WHEN role = 'spy' AND ? = 'spies' THEN 1
            WHEN role = 'civilian' AND ? = 'civilians' THEN 1
            ELSE 0
        END
        WHERE game_id = ?
        """,
        (winner, winner, game_id),
    )

    await db.commit()
    return True


async def cancel_game(game_id: int) -> bool:
    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE games
        SET status = 'cancelled',
            phase = 'finished',
            finished_at = ?
        WHERE id = ?
          AND status IN ('created', 'started', 'voting')
        """,
        (_now(), game_id),
    )

    if cursor.rowcount:
        await db.execute(
            """
            UPDATE rooms
            SET status = 'finished',
                finished_at = ?
            WHERE id = (
                SELECT room_id
                FROM games
                WHERE id = ?
            )
            """,
            (_now(), game_id),
        )

    await db.commit()
    return cursor.rowcount > 0



async def advance_game_round(game_id: int) -> bool:
    """Увеличивает номер раунда после завершённого голосования."""
    db = await get_connection()
    cursor = await db.execute(
        """
        UPDATE games
        SET current_round = current_round + 1
        WHERE id = ?
          AND status = 'started'
          AND phase = 'questions'
        """,
        (game_id,),
    )
    await db.commit()
    return cursor.rowcount > 0
