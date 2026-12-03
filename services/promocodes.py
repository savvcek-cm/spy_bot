from __future__ import annotations

import hashlib
import secrets
import string
from datetime import datetime, timedelta, timezone

from database.connection import get_connection


class PromoCodeError(Exception):
    """Ошибка работы с промокодами."""


def _hash_code(code: str) -> str:
    normalized = code.strip().upper()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _normalize_code(code: str) -> str:
    normalized = code.strip().upper()

    if not normalized:
        raise PromoCodeError("Промокод не может быть пустым.")

    if len(normalized) > 40:
        raise PromoCodeError("Промокод слишком длинный.")

    if not all(
        character in string.ascii_uppercase + string.digits + "_-"
        for character in normalized
    ):
        raise PromoCodeError("Недопустимые символы в промокоде.")

    return normalized


def generate_promo_code(length: int = 12) -> str:
    if not 6 <= length <= 24:
        raise PromoCodeError("Длина промокода должна быть от 6 до 24.")

    alphabet = string.ascii_uppercase + string.digits

    return "".join(
        secrets.choice(alphabet)
        for _ in range(length)
    )


async def create_promo_code(
    creator_id: int,
    reward_spins: int,
    max_activations: int = 1,
    *,
    code: str | None = None,
    expires_in_days: int | None = None,
    description: str = "",
) -> str:
    if creator_id <= 0:
        raise PromoCodeError("Некорректный ID создателя.")

    if reward_spins <= 0:
        raise PromoCodeError("Награда должна быть больше нуля.")

    if not 1 <= max_activations <= 1_000_000:
        raise PromoCodeError("Некорректный лимит активаций.")

    if expires_in_days is not None and not 1 <= expires_in_days <= 3650:
        raise PromoCodeError("Некорректный срок действия.")

    description = description.strip()

    if len(description) > 500:
        raise PromoCodeError("Описание слишком длинное.")

    plain_code = _normalize_code(code or generate_promo_code())
    code_hash = _hash_code(plain_code)

    expires_at = None

    if expires_in_days is not None:
        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(days=expires_in_days)
        ).strftime("%Y-%m-%d %H:%M:%S")

    db = await get_connection()

    async with db.execute(
        "SELECT 1 FROM users WHERE user_id = ?",
        (creator_id,),
    ) as cursor:
        if await cursor.fetchone() is None:
            raise PromoCodeError("Создатель не найден.")

    try:
        cursor = await db.execute(
            """
            INSERT INTO promo_codes (
                code_hash,
                reward_spins,
                max_activations,
                activations_count,
                expires_at,
                created_by,
                description,
                is_active
            )
            VALUES (?, ?, ?, 0, ?, ?, ?, 1)
            """,
            (
                code_hash,
                reward_spins,
                max_activations,
                expires_at,
                creator_id,
                description or None,
            ),
        )

        await db.commit()

    except Exception as error:
        await db.rollback()

        if "UNIQUE constraint failed" in str(error):
            raise PromoCodeError(
                "Такой промокод уже существует."
            ) from error

        raise

    return plain_code


async def deactivate_promo_code(
    creator_id: int,
    code: str,
) -> bool:
    if creator_id <= 0:
        raise PromoCodeError("Некорректный ID создателя.")

    code_hash = _hash_code(_normalize_code(code))
    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE promo_codes
        SET is_active = 0
        WHERE code_hash = ?
        """,
        (code_hash,),
    )

    await db.commit()

    if cursor.rowcount == 0:
        raise PromoCodeError("Промокод не найден.")

    return True


async def get_promo_code_info(code: str):
    code_hash = _hash_code(_normalize_code(code))
    db = await get_connection()

    async with db.execute(
        """
        SELECT
            reward_spins,
            max_activations,
            activations_count,
            expires_at,
            is_active,
            description
        FROM promo_codes
        WHERE code_hash = ?
        """,
        (code_hash,),
    ) as cursor:
        return await cursor.fetchone()


async def list_promo_codes(
    limit: int = 50,
    active_only: bool = False,
):
    limit = max(1, min(int(limit), 100))
    db = await get_connection()

    condition = "WHERE is_active = 1" if active_only else ""

    async with db.execute(
        f"""
        SELECT
            id,
            reward_spins,
            max_activations,
            activations_count,
            expires_at,
            created_by,
            description,
            is_active,
            created_at
        FROM promo_codes
        {condition}
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (limit,),
    ) as cursor:
        return await cursor.fetchall()
