from __future__ import annotations

from typing import Any

from database.connection import get_connection


async def initialize_achievements(
    achievements: list[dict[str, Any]],
) -> int:
    """
    Добавляет достижения в базу.
    Существующие достижения не перезаписываются.
    Возвращает количество добавленных достижений.
    """

    db = await get_connection()
    added = 0

    try:
        for item in achievements:
            achievement_id = str(item.get("achievement_id", "")).strip()
            title = str(item.get("title", "")).strip()
            description = str(item.get("description", "")).strip()

            if not achievement_id or not title or not description:
                continue

            xp_reward = max(0, int(item.get("xp_reward", 0)))
            spins_reward = max(0, int(item.get("spins_reward", 0)))

            cursor = await db.execute(
                """
                INSERT OR IGNORE INTO achievements (
                    achievement_id,
                    title,
                    description,
                    icon,
                    xp_reward,
                    spins_reward,
                    is_active
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    achievement_id,
                    title,
                    description,
                    item.get("icon"),
                    xp_reward,
                    spins_reward,
                    int(bool(item.get("is_active", True))),
                ),
            )

            added += cursor.rowcount

        await db.commit()
        return added

    except Exception:
        await db.rollback()
        raise


async def get_achievement(achievement_id: str):
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM achievements
        WHERE achievement_id = ?
        """,
        (achievement_id,),
    ) as cursor:
        return await cursor.fetchone()


async def get_all_achievements(active_only: bool = True):
    db = await get_connection()

    query = """
        SELECT *
        FROM achievements
    """

    if active_only:
        query += " WHERE is_active = 1"

    query += " ORDER BY achievement_id ASC"

    async with db.execute(query) as cursor:
        return await cursor.fetchall()


async def get_user_achievements(user_id: int):
    if user_id <= 0:
        raise ValueError("Invalid user ID")

    db = await get_connection()

    async with db.execute(
        """
        SELECT
            a.*,
            ua.unlocked_at
        FROM user_achievements AS ua
        JOIN achievements AS a
            ON a.achievement_id = ua.achievement_id
        WHERE ua.user_id = ?
        ORDER BY ua.unlocked_at DESC
        """,
        (user_id,),
    ) as cursor:
        return await cursor.fetchall()


async def has_achievement(
    user_id: int,
    achievement_id: str,
) -> bool:
    if user_id <= 0:
        return False

    db = await get_connection()

    async with db.execute(
        """
        SELECT 1
        FROM user_achievements
        WHERE user_id = ?
          AND achievement_id = ?
        """,
        (user_id, achievement_id),
    ) as cursor:
        return await cursor.fetchone() is not None


async def award_achievement(
    user_id: int,
    achievement_id: str,
) -> bool:
    """
    Выдаёт достижение и начисляет награды один раз.
    Повторное получение не начисляет награды повторно.
    """

    if user_id <= 0:
        raise ValueError("Invalid user ID")

    if not achievement_id:
        raise ValueError("Achievement ID is required")

    db = await get_connection()

    try:
        async with db.execute(
            """
            SELECT
                xp_reward,
                spins_reward
            FROM achievements
            WHERE achievement_id = ?
              AND is_active = 1
            """,
            (achievement_id,),
        ) as cursor:
            achievement = await cursor.fetchone()

        if achievement is None:
            return False

        cursor = await db.execute(
            """
            INSERT OR IGNORE INTO user_achievements (
                user_id,
                achievement_id
            )
            VALUES (?, ?)
            """,
            (user_id, achievement_id),
        )

        if cursor.rowcount == 0:
            await db.commit()
            return False

        xp_reward = achievement["xp_reward"]
        spins_reward = achievement["spins_reward"]

        if xp_reward > 0:
            await db.execute(
                """
                UPDATE user_stats
                SET total_xp = total_xp + ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                """,
                (xp_reward, user_id),
            )

        if spins_reward > 0:
            async with db.execute(
                """
                SELECT balance
                FROM wallets
                WHERE user_id = ?
                """,
                (user_id,),
            ) as cursor:
                wallet = await cursor.fetchone()

            if wallet is None:
                raise ValueError("User wallet does not exist")

            balance_before = wallet["balance"]
            balance_after = balance_before + spins_reward

            await db.execute(
                """
                UPDATE wallets
                SET balance = ?,
                    total_earned = total_earned + ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                """,
                (balance_after, spins_reward, user_id),
            )

            await db.execute(
                """
                INSERT INTO wallet_transactions (
                    user_id,
                    amount,
                    balance_before,
                    balance_after,
                    transaction_type,
                    description,
                    reference_id
                )
                VALUES (?, ?, ?, ?, 'achievement', ?, ?)
                """,
                (
                    user_id,
                    spins_reward,
                    balance_before,
                    balance_after,
                    f"Награда за достижение: {achievement_id}",
                    achievement_id,
                ),
            )

        await db.commit()
        return True

    except Exception:
        await db.rollback()
        raise


async def get_achievement_progress(user_id: int) -> dict[str, int]:
    if user_id <= 0:
        raise ValueError("Invalid user ID")

    db = await get_connection()

    async with db.execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN ua.user_id IS NOT NULL THEN 1 ELSE 0 END)
                AS unlocked
        FROM achievements AS a
        LEFT JOIN user_achievements AS ua
            ON ua.achievement_id = a.achievement_id
           AND ua.user_id = ?
        WHERE a.is_active = 1
        """,
        (user_id,),
    ) as cursor:
        row = await cursor.fetchone()

    return {
        "total": row["total"] or 0,
        "unlocked": row["unlocked"] or 0,
        "remaining": (row["total"] or 0) - (row["unlocked"] or 0),
    }


async def set_achievement_active(
    achievement_id: str,
    is_active: bool,
) -> bool:
    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE achievements
        SET is_active = ?
        WHERE achievement_id = ?
        """,
        (int(is_active), achievement_id),
    )

    await db.commit()
    return cursor.rowcount > 0
