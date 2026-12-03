from __future__ import annotations

from typing import Any

from database.connection import get_connection


class PrefixError(Exception):
    """Ошибка управления префиксами."""


def _validate_prefix(prefix: str) -> str:
    if not isinstance(prefix, str):
        raise PrefixError("Префикс должен быть текстом.")

    prefix = prefix.strip()

    if not prefix:
        raise PrefixError("Префикс не может быть пустым.")

    if len(prefix) > 32:
        raise PrefixError("Максимальная длина префикса — 32 символа.")

    if any(ord(char) < 32 for char in prefix):
        raise PrefixError("Префикс содержит недопустимые символы.")

    return prefix


async def get_user_prefix(user_id: int) -> str | None:
    if user_id <= 0:
        return None

    db = await get_connection()

    async with db.execute(
        """
        SELECT prefix
        FROM player_prefixes
        WHERE user_id = ?
          AND is_active = 1
        """,
        (user_id,),
    ) as cursor:
        row = await cursor.fetchone()

    return row["prefix"] if row else None


async def set_user_prefix(
    user_id: int,
    prefix: str,
    owner_id: int,
    reason: str = "",
) -> bool:
    if user_id <= 0 or owner_id <= 0:
        raise PrefixError("Некорректный ID пользователя.")

    prefix = _validate_prefix(prefix)
    reason = reason.strip()

    if len(reason) > 500:
        raise PrefixError("Причина слишком длинная.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (user_id,),
        ) as cursor:
            target = await cursor.fetchone()

        if target is None:
            raise PrefixError("Игрок не найден.")

        async with db.execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (owner_id,),
        ) as cursor:
            owner = await cursor.fetchone()

        if owner is None:
            raise PrefixError("Владелец не найден.")

        async with db.execute(
            """
            SELECT prefix
            FROM player_prefixes
            WHERE user_id = ?
              AND is_active = 1
            """,
            (user_id,),
        ) as cursor:
            current = await cursor.fetchone()

        old_prefix = current["prefix"] if current else None

        if old_prefix == prefix:
            raise PrefixError("У игрока уже установлен этот префикс.")

        await db.execute(
            """
            INSERT INTO player_prefixes (
                user_id,
                prefix,
                assigned_by,
                is_active
            )
            VALUES (?, ?, ?, 1)
            ON CONFLICT(user_id) DO UPDATE SET
                prefix = excluded.prefix,
                assigned_by = excluded.assigned_by,
                updated_at = CURRENT_TIMESTAMP,
                is_active = 1
            """,
            (user_id, prefix, owner_id),
        )

        await db.execute(
            """
            INSERT INTO prefix_history (
                user_id,
                old_prefix,
                new_prefix,
                changed_by,
                reason
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user_id,
                old_prefix,
                prefix,
                owner_id,
                reason or None,
            ),
        )

        await db.commit()
        return True

    except Exception:
        await db.rollback()
        raise


async def remove_user_prefix(
    user_id: int,
    owner_id: int,
    reason: str = "",
) -> bool:
    if user_id <= 0 or owner_id <= 0:
        raise PrefixError("Некорректный ID пользователя.")

    reason = reason.strip()

    if len(reason) > 500:
        raise PrefixError("Причина слишком длинная.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            """
            SELECT prefix
            FROM player_prefixes
            WHERE user_id = ?
              AND is_active = 1
            """,
            (user_id,),
        ) as cursor:
            current = await cursor.fetchone()

        if current is None:
            raise PrefixError("У игрока нет активного префикса.")

        old_prefix = current["prefix"]

        cursor = await db.execute(
            """
            UPDATE player_prefixes
            SET is_active = 0,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
              AND is_active = 1
            """,
            (user_id,),
        )

        if cursor.rowcount == 0:
            raise PrefixError("Не удалось снять префикс.")

        await db.execute(
            """
            INSERT INTO prefix_history (
                user_id,
                old_prefix,
                new_prefix,
                changed_by,
                reason
            )
            VALUES (?, ?, NULL, ?, ?)
            """,
            (
                user_id,
                old_prefix,
                owner_id,
                reason or None,
            ),
        )

        await db.commit()
        return True

    except Exception:
        await db.rollback()
        raise


async def get_prefix_history(
    user_id: int,
    limit: int = 50,
) -> list[Any]:
    if user_id <= 0:
        return []

    limit = max(1, min(int(limit), 200))
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM prefix_history
        WHERE user_id = ?
        ORDER BY changed_at DESC, id DESC
        LIMIT ?
        """,
        (user_id, limit),
    ) as cursor:
        return await cursor.fetchall()
