from __future__ import annotations

from typing import Any

from database.connection import get_connection


class SupportError(Exception):
    """Ошибка системы поддержки."""


TICKET_CATEGORIES = {
    "payment",
    "purchase",
    "bug",
    "complaint",
    "account",
    "question",
    "other",
}

TICKET_STATUSES = {
    "new",
    "in_progress",
    "waiting",
    "resolved",
    "closed",
}


async def create_ticket(
    user_id: int,
    category: str,
    subject: str,
    message: str,
    attachment_file_id: str | None = None,
) -> int:
    if user_id <= 0:
        raise SupportError("Некорректный ID пользователя.")

    if category not in TICKET_CATEGORIES:
        raise SupportError("Неизвестная категория обращения.")

    subject = subject.strip()
    message = message.strip()

    if not subject or len(subject) > 120:
        raise SupportError("Тема должна содержать от 1 до 120 символов.")

    if not message or len(message) > 4000:
        raise SupportError("Сообщение должно содержать от 1 до 4000 символов.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (user_id,),
        ) as cursor:
            user = await cursor.fetchone()

        if user is None:
            raise SupportError("Пользователь не найден.")

        cursor = await db.execute(
            """
            INSERT INTO support_tickets (
                user_id,
                category,
                subject
            )
            VALUES (?, ?, ?)
            """,
            (user_id, category, subject),
        )

        ticket_id = cursor.lastrowid

        await db.execute(
            """
            INSERT INTO support_messages (
                ticket_id,
                sender_id,
                sender_type,
                message,
                attachment_file_id,
                is_internal
            )
            VALUES (?, ?, 'PLAYER', ?, ?, 0)
            """,
            (
                ticket_id,
                user_id,
                message,
                attachment_file_id,
            ),
        )

        await db.commit()
        return int(ticket_id)

    except Exception:
        await db.rollback()
        raise


async def get_ticket(ticket_id: int) -> Any | None:
    if ticket_id <= 0:
        return None

    db = await get_connection()

    async with db.execute(
        """
        SELECT
            t.*,
            u.username,
            u.first_name,
            u.last_name
        FROM support_tickets AS t
        JOIN users AS u
            ON u.user_id = t.user_id
        WHERE t.id = ?
        """,
        (ticket_id,),
    ) as cursor:
        return await cursor.fetchone()


async def get_user_tickets(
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
        FROM support_tickets
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (user_id, limit),
    ) as cursor:
        return await cursor.fetchall()


async def get_open_tickets(
    limit: int = 50,
) -> list[Any]:
    limit = max(1, min(limit, 100))
    db = await get_connection()

    async with db.execute(
        """
        SELECT
            t.*,
            u.username,
            u.first_name,
            u.last_name
        FROM support_tickets AS t
        JOIN users AS u
            ON u.user_id = t.user_id
        WHERE t.status IN ('new', 'in_progress', 'waiting')
        ORDER BY
            CASE t.status
                WHEN 'new' THEN 1
                WHEN 'in_progress' THEN 2
                WHEN 'waiting' THEN 3
            END,
            t.created_at ASC
        LIMIT ?
        """,
        (limit,),
    ) as cursor:
        return await cursor.fetchall()


async def get_ticket_messages(
    ticket_id: int,
    include_internal: bool = False,
) -> list[Any]:
    if ticket_id <= 0:
        return []

    db = await get_connection()

    query = """
        SELECT *
        FROM support_messages
        WHERE ticket_id = ?
    """

    if not include_internal:
        query += " AND is_internal = 0"

    query += " ORDER BY created_at ASC, id ASC"

    async with db.execute(query, (ticket_id,)) as cursor:
        return await cursor.fetchall()


async def add_ticket_message(
    ticket_id: int,
    sender_id: int,
    message: str,
    sender_type: str,
    attachment_file_id: str | None = None,
    is_internal: bool = False,
) -> int:
    if ticket_id <= 0 or sender_id <= 0:
        raise SupportError("Некорректные данные сообщения.")

    if sender_type not in {"PLAYER", "STAFF", "SYSTEM"}:
        raise SupportError("Неизвестный тип отправителя.")

    message = message.strip()

    if not message and not attachment_file_id:
        raise SupportError("Сообщение не может быть пустым.")

    if len(message) > 4000:
        raise SupportError("Сообщение слишком длинное.")

    db = await get_connection()

    try:
        await db.execute("BEGIN IMMEDIATE")

        async with db.execute(
            """
            SELECT status, user_id
            FROM support_tickets
            WHERE id = ?
            """,
            (ticket_id,),
        ) as cursor:
            ticket = await cursor.fetchone()

        if ticket is None:
            raise SupportError("Обращение не найдено.")

        if ticket["status"] == "closed":
            raise SupportError("Обращение закрыто.")

        if sender_type == "PLAYER":
            if sender_id != ticket["user_id"]:
                raise SupportError("Нельзя отвечать в чужом обращении.")

            if is_internal:
                raise SupportError("Игрок не может создавать внутренние заметки.")

        cursor = await db.execute(
            """
            INSERT INTO support_messages (
                ticket_id,
                sender_id,
                sender_type,
                message,
                attachment_file_id,
                is_internal
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                sender_id,
                sender_type,
                message or "[Вложение]",
                attachment_file_id,
                int(is_internal),
            ),
        )

        if not is_internal:
            new_status = (
                "in_progress"
                if sender_type == "PLAYER"
                else "waiting"
            )

            await db.execute(
                """
                UPDATE support_tickets
                SET status = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (new_status, ticket_id),
            )
        else:
            await db.execute(
                """
                UPDATE support_tickets
                SET updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (ticket_id,),
            )

        await db.commit()
        return int(cursor.lastrowid)

    except Exception:
        await db.rollback()
        raise


async def assign_ticket(
    ticket_id: int,
    staff_id: int | None,
) -> bool:
    if ticket_id <= 0:
        raise SupportError("Некорректный номер обращения.")

    if staff_id is not None and staff_id <= 0:
        raise SupportError("Некорректный ID сотрудника.")

    db = await get_connection()

    try:
        cursor = await db.execute(
            """
            UPDATE support_tickets
            SET assigned_to = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
              AND status != 'closed'
            """,
            (staff_id, ticket_id),
        )

        await db.commit()
        return cursor.rowcount > 0

    except Exception:
        await db.rollback()
        raise


async def change_ticket_status(
    ticket_id: int,
    status: str,
) -> bool:
    if ticket_id <= 0:
        raise SupportError("Некорректный номер обращения.")

    if status not in TICKET_STATUSES:
        raise SupportError("Недопустимый статус обращения.")

    db = await get_connection()

    try:
        cursor = await db.execute(
            """
            UPDATE support_tickets
            SET status = ?,
                updated_at = CURRENT_TIMESTAMP,
                closed_at = CASE
                    WHEN ? = 'closed'
                    THEN CURRENT_TIMESTAMP
                    ELSE NULL
                END
            WHERE id = ?
            """,
            (status, status, ticket_id),
        )

        await db.commit()
        return cursor.rowcount > 0

    except Exception:
        await db.rollback()
        raise
