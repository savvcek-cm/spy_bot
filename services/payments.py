from __future__ import annotations

from typing import Any

from database.connection import get_connection


class PaymentError(Exception):
    """Ошибка платёжной системы."""


PAYMENT_STATUSES = {
    "pending",
    "awaiting_verification",
    "confirmed",
    "rejected",
    "cancelled",
    "refunded",
    "partially_refunded",
}

PRODUCT_TYPES = {
    "SPINS",
    "CARD",
    "OTHER",
}


async def create_payment(
    buyer_id: int,
    product_type: str,
    product_description: str,
    amount_rub: int,
    amount_spins: int = 0,
    payment_method: str | None = None,
) -> int:
    if buyer_id <= 0:
        raise PaymentError("Некорректный ID пользователя.")

    if product_type not in PRODUCT_TYPES:
        raise PaymentError("Неизвестный тип товара.")

    product_description = product_description.strip()

    if not product_description:
        raise PaymentError("Не указано описание покупки.")

    if amount_rub < 0 or amount_spins < 0:
        raise PaymentError("Сумма не может быть отрицательной.")

    if amount_rub == 0 and amount_spins == 0:
        raise PaymentError("Не указана стоимость покупки.")

    db = await get_connection()

    async with db.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (buyer_id,),
    ) as cursor:
        user = await cursor.fetchone()

    if user is None:
        raise PaymentError("Пользователь не найден.")

    async with db.execute(
        """
        SELECT id
        FROM payment_records
        WHERE buyer_id = ?
          AND product_type = ?
          AND product_description = ?
          AND amount_rub = ?
          AND amount_spins = ?
          AND status IN ('pending', 'awaiting_verification')
          AND created_at >= datetime('now', '-15 minutes')
        ORDER BY created_at DESC
        LIMIT 1
        """,
        (
            buyer_id,
            product_type,
            product_description,
            amount_rub,
            amount_spins,
        ),
    ) as cursor:
        existing = await cursor.fetchone()

    if existing is not None:
        return int(existing["id"])

    cursor = await db.execute(
        """
        INSERT INTO payment_records (
            buyer_id,
            product_type,
            product_description,
            amount_rub,
            amount_spins,
            payment_method,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, 'pending')
        """,
        (
            buyer_id,
            product_type,
            product_description,
            amount_rub,
            amount_spins,
            payment_method,
        ),
    )

    await db.commit()
    return int(cursor.lastrowid)


async def get_payment(payment_id: int) -> Any | None:
    if payment_id <= 0:
        return None

    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM payment_records
        WHERE id = ?
        """,
        (payment_id,),
    ) as cursor:
        return await cursor.fetchone()


async def get_user_payments(
    user_id: int,
    limit: int = 20,
) -> list[Any]:
    if user_id <= 0:
        return []

    limit = max(1, min(limit, 100))
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM payment_records
        WHERE buyer_id = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (user_id, limit),
    ) as cursor:
        return await cursor.fetchall()


async def get_pending_payments(
    limit: int = 50,
) -> list[Any]:
    limit = max(1, min(limit, 100))
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM payment_records
        WHERE status IN ('pending', 'awaiting_verification')
        ORDER BY created_at ASC
        LIMIT ?
        """,
        (limit,),
    ) as cursor:
        return await cursor.fetchall()


async def submit_payment_evidence(
    payment_id: int,
    buyer_id: int,
    evidence_reference: str,
    note: str = "",
) -> bool:
    if payment_id <= 0 or buyer_id <= 0:
        raise PaymentError("Некорректные данные платежа.")

    evidence_reference = evidence_reference.strip()

    if not evidence_reference:
        raise PaymentError("Необходимо приложить подтверждение оплаты.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            """
            SELECT buyer_id, status
            FROM payment_records
            WHERE id = ?
            """,
            (payment_id,),
        ) as cursor:
            payment = await cursor.fetchone()

        if payment is None:
            raise PaymentError("Платёж не найден.")

        if payment["buyer_id"] != buyer_id:
            raise PaymentError("Это не твой платёж.")

        if payment["status"] not in {"pending", "awaiting_verification"}:
            raise PaymentError("Этот платёж нельзя изменить.")

        async with db.execute(
            """
            SELECT id
            FROM payment_verifications
            WHERE payment_id = ?
              AND verification_status = 'needs_review'
            LIMIT 1
            """,
            (payment_id,),
        ) as cursor:
            existing_evidence = await cursor.fetchone()

        if existing_evidence is not None:
            raise PaymentError("Подтверждения по этой заявке уже отправлены.")

        await db.execute(
            """
            UPDATE payment_records
            SET status = 'awaiting_verification',
                updated_at = CURRENT_TIMESTAMP,
                note = ?
            WHERE id = ?
            """,
            (note[:1000], payment_id),
        )

        await db.execute(
            """
            INSERT INTO payment_verifications (
                payment_id,
                verified_by,
                verification_status,
                evidence_reference,
                note
            )
            VALUES (?, ?, 'needs_review', ?, ?)
            """,
            (
                payment_id,
                buyer_id,
                evidence_reference,
                note[:1000],
            ),
        )

        await db.commit()
        return True

    except Exception:
        await db.rollback()
        raise


async def verify_payment(
    payment_id: int,
    staff_id: int,
    note: str = "",
) -> bool:
    """
    Подтверждает платёж и начисляет шпины один раз.

    Вызывать только после проверки полномочий сотрудника.
    """

    if payment_id <= 0 or staff_id <= 0:
        raise PaymentError("Некорректные данные.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            """
            SELECT *
            FROM payment_records
            WHERE id = ?
            """,
            (payment_id,),
        ) as cursor:
            payment = await cursor.fetchone()

        if payment is None:
            raise PaymentError("Платёж не найден.")

        if payment["status"] == "confirmed":
            raise PaymentError("Платёж уже подтверждён.")

        if payment["status"] not in {
            "pending",
            "awaiting_verification",
        }:
            raise PaymentError("Этот платёж нельзя подтвердить.")

        amount = payment["amount_spins"]
        buyer_id = payment["buyer_id"]

        if amount > 0:
            async with db.execute(
                """
                SELECT balance
                FROM wallets
                WHERE user_id = ?
                """,
                (buyer_id,),
            ) as cursor:
                wallet = await cursor.fetchone()

            if wallet is None:
                raise PaymentError("Кошелёк покупателя не найден.")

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
                (after, amount, buyer_id),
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
                VALUES (?, ?, ?, ?, 'admin_adjustment', ?, ?)
                """,
                (
                    buyer_id,
                    amount,
                    before,
                    after,
                    "Начисление за подтверждённый платёж",
                    str(payment_id),
                ),
            )

        await db.execute(
            """
            UPDATE payment_records
            SET status = 'confirmed',
                handled_by = ?,
                verified_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP,
                note = ?
            WHERE id = ?
            """,
            (staff_id, note[:1000], payment_id),
        )

        await db.execute(
            """
            INSERT INTO payment_verifications (
                payment_id,
                verified_by,
                verification_status,
                note
            )
            VALUES (?, ?, 'confirmed', ?)
            """,
            (payment_id, staff_id, note[:1000]),
        )

        await db.commit()
        return True

    except Exception:
        await db.rollback()
        raise


async def reject_payment(
    payment_id: int,
    staff_id: int,
    reason: str,
) -> bool:
    if payment_id <= 0 or staff_id <= 0:
        raise PaymentError("Некорректные данные.")

    reason = reason.strip()

    if not reason:
        raise PaymentError("Укажи причину отказа.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            """
            SELECT status
            FROM payment_records
            WHERE id = ?
            """,
            (payment_id,),
        ) as cursor:
            payment = await cursor.fetchone()

        if payment is None:
            raise PaymentError("Платёж не найден.")

        if payment["status"] not in {
            "pending",
            "awaiting_verification",
        }:
            raise PaymentError("Этот платёж нельзя отклонить.")

        await db.execute(
            """
            UPDATE payment_records
            SET status = 'rejected',
                handled_by = ?,
                updated_at = CURRENT_TIMESTAMP,
                note = ?
            WHERE id = ?
            """,
            (staff_id, reason[:1000], payment_id),
        )

        await db.execute(
            """
            INSERT INTO payment_verifications (
                payment_id,
                verified_by,
                verification_status,
                note
            )
            VALUES (?, ?, 'rejected', ?)
            """,
            (payment_id, staff_id, reason[:1000]),
        )

        await db.commit()
        return True

    except Exception:
        await db.rollback()
        raise



async def get_payment_evidence(payment_id: int) -> str | None:
    """Return the latest submitted evidence payload for staff review."""
    if payment_id <= 0:
        return None
    db = await get_connection()
    async with db.execute(
        """
        SELECT evidence_reference
        FROM payment_verifications
        WHERE payment_id = ?
          AND verification_status = 'needs_review'
          AND evidence_reference IS NOT NULL
        ORDER BY id DESC
        LIMIT 1
        """,
        (payment_id,),
    ) as cursor:
        row = await cursor.fetchone()
    return str(row["evidence_reference"]) if row else None
