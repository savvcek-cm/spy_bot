from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from database.connection import get_connection


class BetaAccessError(Exception):
    """Ошибка управления доступом к бета-тестированию."""


async def has_beta_access(user_id: int) -> bool:
    if user_id <= 0:
        return False

    db = await get_connection()

    async with db.execute(
        """
        SELECT user_id
        FROM beta_access
        WHERE user_id = ?
          AND is_active = 1
          AND (
              expires_at IS NULL
              OR expires_at > CURRENT_TIMESTAMP
          )
        """,
        (user_id,),
    ) as cursor:
        return await cursor.fetchone() is not None


async def grant_beta_access(
    user_id: int,
    granted_by: int,
    *,
    expires_in_days: int | None = None,
    note: str = "",
) -> bool:
    if user_id <= 0 or granted_by <= 0:
        raise BetaAccessError("Некорректный ID пользователя.")

    if expires_in_days is not None and not 1 <= expires_in_days <= 3650:
        raise BetaAccessError("Срок доступа должен быть от 1 до 3650 дней.")

    note = note.strip()

    if len(note) > 1000:
        raise BetaAccessError("Примечание слишком длинное.")

    expires_at = None

    if expires_in_days is not None:
        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(days=expires_in_days)
        ).strftime("%Y-%m-%d %H:%M:%S")

    db = await get_connection()

    async with db.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (user_id,),
    ) as cursor:
        if await cursor.fetchone() is None:
            raise BetaAccessError("Пользователь не найден.")

    async with db.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (granted_by,),
    ) as cursor:
        if await cursor.fetchone() is None:
            raise BetaAccessError("Выдавший доступ сотрудник не найден.")

    await db.execute(
        """
        INSERT INTO beta_access (
            user_id,
            granted_by,
            expires_at,
            is_active,
            note
        )
        VALUES (?, ?, ?, 1, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            granted_by = excluded.granted_by,
            granted_at = CURRENT_TIMESTAMP,
            expires_at = excluded.expires_at,
            is_active = 1,
            note = excluded.note
        """,
        (
            user_id,
            granted_by,
            expires_at,
            note or None,
        ),
    )

    await db.commit()
    return True


async def revoke_beta_access(
    user_id: int,
) -> bool:
    if user_id <= 0:
        raise BetaAccessError("Некорректный ID пользователя.")

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE beta_access
        SET is_active = 0
        WHERE user_id = ?
          AND is_active = 1
        """,
        (user_id,),
    )

    await db.commit()

    if cursor.rowcount == 0:
        raise BetaAccessError(
            "Активный доступ не найден."
        )

    return True


async def get_beta_access(
    user_id: int,
) -> Any | None:
    if user_id <= 0:
        return None

    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM beta_access
        WHERE user_id = ?
        """,
        (user_id,),
    ) as cursor:
        return await cursor.fetchone()


async def get_beta_users(
    active_only: bool = True,
    limit: int = 100,
) -> list[Any]:
    limit = max(1, min(int(limit), 500))
    db = await get_connection()

    condition = "WHERE is_active = 1" if active_only else ""

    async with db.execute(
        f"""
        SELECT
            beta_access.*,
            users.username,
            users.first_name,
            users.last_name
        FROM beta_access
        LEFT JOIN users
            ON users.user_id = beta_access.user_id
        {condition}
        ORDER BY beta_access.granted_at DESC
        LIMIT ?
        """,
        (limit,),
    ) as cursor:
        return await cursor.fetchall()


async def cleanup_expired_beta_access() -> int:
    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE beta_access
        SET is_active = 0
        WHERE is_active = 1
          AND expires_at IS NOT NULL
          AND expires_at <= CURRENT_TIMESTAMP
        """
    )

    await db.commit()
    return cursor.rowcount
