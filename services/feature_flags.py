from __future__ import annotations

from typing import Any

from config import ENVIRONMENT
from database.connection import get_connection


class FeatureFlagError(Exception):
    """Ошибка управления функциями."""


VALID_ENVIRONMENTS = {
    "production",
    "beta",
    "test",
    "all",
}


async def is_feature_enabled(
    flag_key: str,
    default: bool = False,
) -> bool:
    flag_key = flag_key.strip()

    if not flag_key:
        raise FeatureFlagError("Не указано название функции.")

    db = await get_connection()

    async with db.execute(
        """
        SELECT is_enabled
        FROM feature_flags
        WHERE flag_key = ?
          AND environment IN (?, 'all')
        ORDER BY
            CASE WHEN environment = ? THEN 0 ELSE 1 END
        LIMIT 1
        """,
        (flag_key, ENVIRONMENT, ENVIRONMENT),
    ) as cursor:
        row = await cursor.fetchone()

    if row is None:
        return default

    return bool(row["is_enabled"])


async def set_feature_flag(
    flag_key: str,
    description: str,
    is_enabled: bool,
    staff_id: int,
    environment: str | None = None,
) -> bool:
    flag_key = flag_key.strip()
    description = description.strip()
    environment = environment or ENVIRONMENT

    if not flag_key or len(flag_key) > 100:
        raise FeatureFlagError("Некорректное название функции.")

    if not description:
        raise FeatureFlagError("Добавь описание функции.")

    if len(description) > 500:
        raise FeatureFlagError("Описание слишком длинное.")

    if environment not in VALID_ENVIRONMENTS:
        raise FeatureFlagError("Неизвестная среда.")

    if staff_id <= 0:
        raise FeatureFlagError("Некорректный ID сотрудника.")

    db = await get_connection()

    await db.execute(
        """
        INSERT INTO feature_flags (
            flag_key,
            description,
            is_enabled,
            environment,
            updated_by,
            updated_at
        )
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(flag_key) DO UPDATE SET
            description = excluded.description,
            is_enabled = excluded.is_enabled,
            environment = excluded.environment,
            updated_by = excluded.updated_by,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            flag_key,
            description,
            int(is_enabled),
            environment,
            staff_id,
        ),
    )

    await db.commit()
    return True


async def get_feature_flag(
    flag_key: str,
) -> Any | None:
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM feature_flags
        WHERE flag_key = ?
        """,
        (flag_key.strip(),),
    ) as cursor:
        return await cursor.fetchone()


async def get_all_feature_flags(
    environment: str | None = None,
) -> list[Any]:
    db = await get_connection()

    if environment is not None:
        if environment not in VALID_ENVIRONMENTS:
            raise FeatureFlagError("Неизвестная среда.")

        async with db.execute(
            """
            SELECT *
            FROM feature_flags
            WHERE environment = ?
               OR environment = 'all'
            ORDER BY flag_key
            """,
            (environment,),
        ) as cursor:
            return await cursor.fetchall()

    async with db.execute(
        """
        SELECT *
        FROM feature_flags
        ORDER BY environment, flag_key
        """
    ) as cursor:
        return await cursor.fetchall()


async def delete_feature_flag(
    flag_key: str,
) -> bool:
    flag_key = flag_key.strip()

    if not flag_key:
        raise FeatureFlagError("Не указано название функции.")

    db = await get_connection()

    cursor = await db.execute(
        """
        DELETE FROM feature_flags
        WHERE flag_key = ?
        """,
        (flag_key,),
    )

    await db.commit()

    if cursor.rowcount == 0:
        raise FeatureFlagError("Функция не найдена.")

    return True
