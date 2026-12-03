from __future__ import annotations

import hashlib
from typing import Any

from database.connection import get_connection


class EconomyError(Exception):
    """Ошибка игровой экономики."""


ALLOWED_TRANSACTION_TYPES = {
    "game_reward",
    "purchase",
    "refund",
    "promo",
    "achievement",
    "admin_adjustment",
    "event_reward",
}


def _hash_promo_code(code: str) -> str:
    normalized = code.strip().upper()

    if not normalized:
        raise EconomyError("Промокод не может быть пустым.")

    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


async def get_wallet(user_id: int) -> dict[str, int]:
    if user_id <= 0:
        raise EconomyError("Некорректный ID пользователя.")

    db = await get_connection()

    async with db.execute(
        """
        SELECT balance, total_earned, total_spent
        FROM wallets
        WHERE user_id = ?
        """,
        (user_id,),
    ) as cursor:
        row = await cursor.fetchone()

    if row is None:
        raise EconomyError("Кошелёк пользователя не найден.")

    return {
        "balance": row["balance"],
        "total_earned": row["total_earned"],
        "total_spent": row["total_spent"],
    }


async def add_spins(
    user_id: int,
    amount: int,
    transaction_type: str,
    description: str = "",
    reference_id: str | None = None,
) -> int:
    if user_id <= 0 or amount <= 0:
        raise EconomyError("Некорректная сумма или ID.")

    if transaction_type not in ALLOWED_TRANSACTION_TYPES:
        raise EconomyError("Недопустимый тип операции.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            "SELECT balance FROM wallets WHERE user_id = ?",
            (user_id,),
        ) as cursor:
            wallet = await cursor.fetchone()

        if wallet is None:
            raise EconomyError("Кошелёк не найден.")

        before = wallet["balance"]
        after = before + amount

        await db.execute(
            """
            UPDATE wallets
            SET balance = ?,
                total_earned = total_earned + ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
            """,
            (after, amount, user_id),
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
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                amount,
                before,
                after,
                transaction_type,
                description,
                reference_id,
            ),
        )

        await db.commit()
        return after

    except Exception:
        await db.rollback()
        raise


async def spend_spins(
    user_id: int,
    amount: int,
    description: str = "",
    reference_id: str | None = None,
) -> int:
    if user_id <= 0 or amount <= 0:
        raise EconomyError("Некорректная сумма или ID.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            "SELECT balance FROM wallets WHERE user_id = ?",
            (user_id,),
        ) as cursor:
            wallet = await cursor.fetchone()

        if wallet is None:
            raise EconomyError("Кошелёк не найден.")

        before = wallet["balance"]

        if before < amount:
            raise EconomyError("Недостаточно шпинов.")

        after = before - amount

        await db.execute(
            """
            UPDATE wallets
            SET balance = ?,
                total_spent = total_spent + ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
            """,
            (after, amount, user_id),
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
            VALUES (?, ?, ?, ?, 'purchase', ?, ?)
            """,
            (
                user_id,
                -amount,
                before,
                after,
                description,
                reference_id,
            ),
        )

        await db.commit()
        return after

    except Exception:
        await db.rollback()
        raise


async def get_card_catalog(
    active_only: bool = True,
) -> list[Any]:
    db = await get_connection()

    query = "SELECT * FROM cards"

    if active_only:
        query += " WHERE is_active = 1"

    query += " ORDER BY price_spins ASC"

    async with db.execute(query) as cursor:
        return await cursor.fetchall()


async def get_user_cards(user_id: int) -> list[Any]:
    if user_id <= 0:
        raise EconomyError("Некорректный ID пользователя.")

    db = await get_connection()

    async with db.execute(
        """
        SELECT
            c.card_id,
            c.title,
            c.description,
            c.card_type,
            c.max_uses,
            uc.quantity
        FROM user_cards AS uc
        JOIN cards AS c
            ON c.card_id = uc.card_id
        WHERE uc.user_id = ?
          AND uc.quantity > 0
        ORDER BY c.title
        """,
        (user_id,),
    ) as cursor:
        return await cursor.fetchall()


async def purchase_card(
    user_id: int,
    card_id: str,
) -> int:
    if user_id <= 0 or not card_id:
        raise EconomyError("Некорректные данные покупки.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            """
            SELECT title, price_spins
            FROM cards
            WHERE card_id = ?
              AND is_active = 1
            """,
            (card_id,),
        ) as cursor:
            card = await cursor.fetchone()

        if card is None:
            raise EconomyError("Карточка недоступна.")

        price = card["price_spins"]

        async with db.execute(
            "SELECT balance FROM wallets WHERE user_id = ?",
            (user_id,),
        ) as cursor:
            wallet = await cursor.fetchone()

        if wallet is None:
            raise EconomyError("Кошелёк не найден.")

        before = wallet["balance"]

        if before < price:
            raise EconomyError("Недостаточно шпинов.")

        after = before - price

        await db.execute(
            """
            UPDATE wallets
            SET balance = ?,
                total_spent = total_spent + ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
            """,
            (after, price, user_id),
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
            VALUES (?, ?, ?, ?, 'purchase', ?, ?)
            """,
            (
                user_id,
                -price,
                before,
                after,
                f"Покупка карточки: {card['title']}",
                card_id,
            ),
        )

        await db.execute(
            """
            INSERT INTO user_cards (
                user_id,
                card_id,
                quantity
            )
            VALUES (?, ?, 1)
            ON CONFLICT(user_id, card_id)
            DO UPDATE SET quantity = quantity + 1
            """,
            (user_id, card_id),
        )

        await db.commit()
        return after

    except Exception:
        await db.rollback()
        raise


async def use_card(
    user_id: int,
    card_id: str,
) -> int:
    if user_id <= 0 or not card_id:
        raise EconomyError("Некорректные данные карточки.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        cursor = await db.execute(
            """
            UPDATE user_cards
            SET quantity = quantity - 1
            WHERE user_id = ?
              AND card_id = ?
              AND quantity > 0
            """,
            (user_id, card_id),
        )

        if cursor.rowcount == 0:
            raise EconomyError("У тебя нет этой карточки.")

        async with db.execute(
            """
            SELECT quantity
            FROM user_cards
            WHERE user_id = ?
              AND card_id = ?
            """,
            (user_id, card_id),
        ) as cursor:
            row = await cursor.fetchone()

        await db.commit()
        return row["quantity"] if row else 0

    except Exception:
        await db.rollback()
        raise


async def redeem_promo_code(
    user_id: int,
    code: str,
) -> int:
    if user_id <= 0:
        raise EconomyError("Некорректный ID пользователя.")

    code_hash = _hash_promo_code(code)
    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            """
            SELECT
                id,
                reward_spins,
                max_activations,
                activations_count
            FROM promo_codes
            WHERE code_hash = ?
              AND is_active = 1
              AND (
                  expires_at IS NULL
                  OR expires_at > CURRENT_TIMESTAMP
              )
              AND activations_count < max_activations
            """,
            (code_hash,),
        ) as cursor:
            promo = await cursor.fetchone()

        if promo is None:
            raise EconomyError("Промокод недействителен или закончился.")

        async with db.execute(
            "SELECT balance FROM wallets WHERE user_id = ?",
            (user_id,),
        ) as cursor:
            wallet = await cursor.fetchone()

        if wallet is None:
            raise EconomyError("Кошелёк не найден.")

        cursor = await db.execute(
            """
            INSERT OR IGNORE INTO promo_redemptions (
                promo_id,
                user_id
            )
            VALUES (?, ?)
            """,
            (promo["id"], user_id),
        )

        if cursor.rowcount == 0:
            raise EconomyError("Ты уже использовал этот промокод.")

        cursor = await db.execute(
            """
            UPDATE promo_codes
            SET activations_count = activations_count + 1
            WHERE id = ?
              AND is_active = 1
              AND activations_count < max_activations
            """,
            (promo["id"],),
        )

        if cursor.rowcount == 0:
            raise EconomyError("Лимит активаций промокода исчерпан.")

        amount = promo["reward_spins"]
        before = wallet["balance"]
        after = before + amount

        if amount > 0:
            await db.execute(
                """
                UPDATE wallets
                SET balance = ?,
                    total_earned = total_earned + ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
                """,
                (after, amount, user_id),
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
                VALUES (?, ?, ?, ?, 'promo', ?, ?)
                """,
                (
                    user_id,
                    amount,
                    before,
                    after,
                    "Активация промокода",
                    str(promo["id"]),
                ),
            )

        await db.commit()
        return after

    except Exception:
        await db.rollback()
        raise
