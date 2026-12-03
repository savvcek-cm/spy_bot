from __future__ import annotations

from datetime import datetime, timezone

from aiogram.types import User

from database.connection import get_connection


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _display_name(user: User) -> str:
    name = " ".join(
        part for part in (user.first_name, user.last_name)
        if part
    ).strip()

    return name or user.username or str(user.id)


async def register_user(user: User) -> bool:
    """
    Регистрирует игрока или обновляет его данные.

    Возвращает True, если пользователь создан впервые.
    Возвращает False, если пользователь уже существовал.
    """

    if user.id <= 0:
        raise ValueError("Invalid Telegram user ID")

    db = await get_connection()
    now = _now()

    async with db.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (user.id,),
    ) as cursor:
        existing = await cursor.fetchone()

    await db.execute(
        """
        INSERT INTO users (
            user_id,
            username,
            first_name,
            last_name,
            display_name,
            language_code,
            registered_at,
            last_seen_at,
            updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id)
        DO UPDATE SET
            username = excluded.username,
            first_name = excluded.first_name,
            last_name = excluded.last_name,
            display_name = excluded.display_name,
            language_code = excluded.language_code,
            last_seen_at = excluded.last_seen_at,
            updated_at = excluded.updated_at
        """,
        (
            user.id,
            user.username,
            user.first_name,
            user.last_name,
            _display_name(user),
            user.language_code or "ru",
            now,
            now,
            now,
        ),
    )

    await db.execute(
        """
        INSERT OR IGNORE INTO user_profiles (user_id)
        VALUES (?)
        """,
        (user.id,),
    )

    await db.execute(
        """
        INSERT OR IGNORE INTO wallets (user_id)
        VALUES (?)
        """,
        (user.id,),
    )

    await db.execute(
        """
        INSERT OR IGNORE INTO user_stats (user_id)
        VALUES (?)
        """,
        (user.id,),
    )

    await db.commit()

    return existing is None


async def get_user(user_id: int):
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM users
        WHERE user_id = ?
        """,
        (user_id,),
    ) as cursor:
        return await cursor.fetchone()


async def get_user_profile(user_id: int):
    db = await get_connection()

    async with db.execute(
        """
        SELECT
            u.user_id,
            u.username,
            u.first_name,
            u.last_name,
            u.display_name,
            u.language_code,
            u.is_blocked,
            u.is_banned,
            u.ban_reason,
            u.registered_at,
            u.last_seen_at,
            p.nickname,
            p.description,
            p.avatar_file_id,
            p.is_private
        FROM users AS u
        LEFT JOIN user_profiles AS p
            ON p.user_id = u.user_id
        WHERE u.user_id = ?
        """,
        (user_id,),
    ) as cursor:
        return await cursor.fetchone()


async def update_nickname(
    user_id: int,
    nickname: str,
) -> bool:
    nickname = nickname.strip()

    if not 2 <= len(nickname) <= 24:
        raise ValueError(
            "Nickname must contain between 2 and 24 characters"
        )

    db = await get_connection()

    async with db.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (user_id,),
    ) as cursor:
        user = await cursor.fetchone()

    if user is None:
        return False

    await db.execute(
        """
        UPDATE user_profiles
        SET nickname = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE user_id = ?
        """,
        (nickname, user_id),
    )

    await db.commit()
    return True


async def update_description(
    user_id: int,
    description: str,
) -> bool:
    description = description.strip()

    if len(description) > 300:
        raise ValueError(
            "Description cannot exceed 300 characters"
        )

    db = await get_connection()

    async with db.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (user_id,),
    ) as cursor:
        user = await cursor.fetchone()

    if user is None:
        return False

    await db.execute(
        """
        UPDATE user_profiles
        SET description = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE user_id = ?
        """,
        (description or None, user_id),
    )

    await db.commit()
    return True


async def set_profile_privacy(
    user_id: int,
    is_private: bool,
) -> bool:
    db = await get_connection()

    async with db.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (user_id,),
    ) as cursor:
        user = await cursor.fetchone()

    if user is None:
        return False

    await db.execute(
        """
        UPDATE user_profiles
        SET is_private = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE user_id = ?
        """,
        (int(is_private), user_id),
    )

    await db.commit()
    return True


async def set_user_blocked(
    user_id: int,
    is_blocked: bool,
) -> bool:
    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE users
        SET is_blocked = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE user_id = ?
        """,
        (int(is_blocked), user_id),
    )

    await db.commit()
    return cursor.rowcount > 0


async def set_user_banned(
    user_id: int,
    is_banned: bool,
    reason: str | None = None,
) -> bool:
    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE users
        SET is_banned = ?,
            ban_reason = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE user_id = ?
        """,
        (
            int(is_banned),
            reason.strip() if is_banned and reason else None,
            user_id,
        ),
    )

    await db.commit()
    return cursor.rowcount > 0


async def is_user_banned(user_id: int) -> bool:
    db = await get_connection()

    async with db.execute(
        """
        SELECT is_banned
        FROM users
        WHERE user_id = ?
        """,
        (user_id,),
    ) as cursor:
        row = await cursor.fetchone()

    return bool(row["is_banned"]) if row else False


async def is_user_blocked(user_id: int) -> bool:
    db = await get_connection()

    async with db.execute(
        """
        SELECT is_blocked
        FROM users
        WHERE user_id = ?
        """,
        (user_id,),
    ) as cursor:
        row = await cursor.fetchone()

    return bool(row["is_blocked"]) if row else False
