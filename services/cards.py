from __future__ import annotations

from typing import Any

from database.connection import get_connection


class CardError(Exception):
    """Ошибка работы с карточками."""


DEFAULT_CARDS = [
    {
        "card_id": "spy_hint",
        "title": "Подсказка шпиону",
        "description": "Получить небольшую подсказку о локации.",
        "price_spins": 45,
        "card_type": "spy",
        "max_uses": 1,
        "is_active": 1,
    },
    {
        "card_id": "observation",
        "title": "Наблюдение",
        "description": "Получить дополнительную игровую информацию.",
        "price_spins": 55,
        "card_type": "general",
        "max_uses": 1,
        "is_active": 1,
    },
    {
        "card_id": "alibi_check",
        "title": "Проверка алиби",
        "description": "Получить дополнительную возможность проверить ответ.",
        "price_spins": 65,
        "card_type": "civilian",
        "max_uses": 1,
        "is_active": 1,
    },
    {
        "card_id": "protection",
        "title": "Защита",
        "description": "Один раз защититься от специального эффекта.",
        "price_spins": 85,
        "card_type": "general",
        "max_uses": 1,
        "is_active": 1,
    },
    {
        "card_id": "special_hint",
        "title": "Особая подсказка",
        "description": "Получить более подробную подсказку шпиону.",
        "price_spins": 110,
        "card_type": "spy",
        "max_uses": 1,
        "is_active": 1,
    },
]


async def initialize_cards() -> int:
    db = await get_connection()
    inserted = 0

    try:
        for card in DEFAULT_CARDS:
            cursor = await db.execute(
                """
                INSERT OR IGNORE INTO cards (
                    card_id,
                    title,
                    description,
                    price_spins,
                    card_type,
                    max_uses,
                    is_active
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    card["card_id"],
                    card["title"],
                    card["description"],
                    card["price_spins"],
                    card["card_type"],
                    card["max_uses"],
                    card["is_active"],
                ),
            )
            inserted += max(cursor.rowcount, 0)

        await db.commit()
        return inserted

    except Exception:
        await db.rollback()
        raise


async def get_card(card_id: str) -> Any | None:
    if not card_id:
        return None

    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM cards
        WHERE card_id = ?
          AND is_active = 1
        """,
        (card_id,),
    ) as cursor:
        return await cursor.fetchone()


async def get_card_catalog() -> list[Any]:
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM cards
        WHERE is_active = 1
        ORDER BY price_spins ASC, card_id ASC
        """
    ) as cursor:
        return await cursor.fetchall()


async def update_card_price(
    card_id: str,
    price: int,
) -> bool:
    if not card_id:
        raise CardError("Не указан ID карточки.")

    if price <= 0:
        raise CardError("Цена должна быть больше нуля.")

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE cards
        SET price_spins = ?
        WHERE card_id = ?
        """,
        (price, card_id),
    )

    await db.commit()

    if cursor.rowcount == 0:
        raise CardError("Карточка не найдена.")

    return True


async def set_card_active(
    card_id: str,
    is_active: bool,
) -> bool:
    if not card_id:
        raise CardError("Не указан ID карточки.")

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE cards
        SET is_active = ?
        WHERE card_id = ?
        """,
        (int(is_active), card_id),
    )

    await db.commit()

    if cursor.rowcount == 0:
        raise CardError("Карточка не найдена.")

    return True


async def get_user_card_inventory(
    user_id: int,
) -> list[Any]:
    if user_id <= 0:
        return []

    db = await get_connection()

    async with db.execute(
        """
        SELECT
            user_cards.*,
            cards.title,
            cards.description,
            cards.price_spins,
            cards.card_type,
            cards.max_uses
        FROM user_cards
        JOIN cards
            ON cards.card_id = user_cards.card_id
        WHERE user_cards.user_id = ?
          AND user_cards.quantity > 0
        ORDER BY cards.price_spins ASC
        """,
        (user_id,),
    ) as cursor:
        return await cursor.fetchall()
