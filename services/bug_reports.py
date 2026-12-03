from __future__ import annotations

from typing import Any

from config import ENVIRONMENT
from database.connection import get_connection


class BugReportError(Exception):
    """Ошибка работы с баг-репортами."""


BUG_STATUSES = {
    "new",
    "in_progress",
    "testing",
    "fixed",
    "rejected",
}

BUG_ENVIRONMENTS = {
    "production",
    "beta",
    "test",
}


def _validate_id(value: int, field: str = "ID") -> int:
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise BugReportError(f"Некорректный {field}.")

    if value <= 0:
        raise BugReportError(f"Некорректный {field}.")

    return value


async def create_bug_report(
    user_id: int,
    description: str,
    steps_to_reproduce: str = "",
    attachment_file_id: str | None = None,
    app_version: str | None = None,
    environment: str | None = None,
) -> int:
    user_id = _validate_id(user_id, "ID пользователя")

    description = description.strip()
    steps_to_reproduce = steps_to_reproduce.strip()

    if len(description) < 10:
        raise BugReportError(
            "Опиши ошибку подробнее (минимум 10 символов)."
        )

    if len(description) > 5000:
        raise BugReportError("Описание слишком длинное.")

    if len(steps_to_reproduce) > 5000:
        raise BugReportError("Описание шагов слишком длинное.")

    environment = environment or ENVIRONMENT

    if environment not in BUG_ENVIRONMENTS:
        raise BugReportError("Неизвестная среда.")

    db = await get_connection()

    async with db.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (user_id,),
    ) as cursor:
        user = await cursor.fetchone()

    if user is None:
        raise BugReportError("Пользователь не найден.")

    cursor = await db.execute(
        """
        INSERT INTO bug_reports (
            user_id,
            description,
            steps_to_reproduce,
            attachment_file_id,
            environment,
            app_version
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            description,
            steps_to_reproduce or None,
            attachment_file_id,
            environment,
            app_version,
        ),
    )

    await db.commit()
    return int(cursor.lastrowid)


async def get_bug_report(
    report_id: int,
) -> Any | None:
    report_id = _validate_id(report_id, "ID отчёта")
    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM bug_reports
        WHERE id = ?
        """,
        (report_id,),
    ) as cursor:
        return await cursor.fetchone()


async def get_user_bug_reports(
    user_id: int,
    limit: int = 20,
) -> list[Any]:
    user_id = _validate_id(user_id, "ID пользователя")
    limit = max(1, min(int(limit), 100))

    db = await get_connection()

    async with db.execute(
        """
        SELECT *
        FROM bug_reports
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (user_id, limit),
    ) as cursor:
        return await cursor.fetchall()


async def get_bug_reports(
    status: str | None = None,
    environment: str | None = None,
    limit: int = 50,
) -> list[Any]:
    if status is not None and status not in BUG_STATUSES:
        raise BugReportError("Неизвестный статус.")

    if environment is not None and environment not in BUG_ENVIRONMENTS:
        raise BugReportError("Неизвестная среда.")

    limit = max(1, min(int(limit), 100))

    conditions = []
    params: list[Any] = []

    if status:
        conditions.append("status = ?")
        params.append(status)

    if environment:
        conditions.append("environment = ?")
        params.append(environment)

    where = (
        "WHERE " + " AND ".join(conditions)
        if conditions
        else ""
    )

    db = await get_connection()

    async with db.execute(
        f"""
        SELECT *
        FROM bug_reports
        {where}
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (*params, limit),
    ) as cursor:
        return await cursor.fetchall()


async def assign_bug_report(
    report_id: int,
    staff_id: int,
) -> bool:
    report_id = _validate_id(report_id, "ID отчёта")
    staff_id = _validate_id(staff_id, "ID сотрудника")

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE bug_reports
        SET assigned_to = ?,
            status = CASE
                WHEN status = 'new' THEN 'in_progress'
                ELSE status
            END,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
          AND status NOT IN ('fixed', 'rejected')
        """,
        (staff_id, report_id),
    )

    await db.commit()

    if cursor.rowcount == 0:
        raise BugReportError(
            "Отчёт не найден или уже закрыт."
        )

    return True


async def update_bug_status(
    report_id: int,
    staff_id: int,
    status: str,
    resolution_note: str = "",
) -> bool:
    report_id = _validate_id(report_id, "ID отчёта")
    staff_id = _validate_id(staff_id, "ID сотрудника")

    if status not in BUG_STATUSES:
        raise BugReportError("Неизвестный статус.")

    resolution_note = resolution_note.strip()

    if len(resolution_note) > 2000:
        raise BugReportError("Комментарий слишком длинный.")

    if status in {"fixed", "rejected"} and not resolution_note:
        raise BugReportError(
            "Для закрытия отчёта укажи причину или результат."
        )

    db = await get_connection()

    cursor = await db.execute(
        """
        UPDATE bug_reports
        SET status = ?,
            resolution_note = ?,
            updated_at = CURRENT_TIMESTAMP,
            resolved_at = CASE
                WHEN ? IN ('fixed', 'rejected')
                    THEN CURRENT_TIMESTAMP
                ELSE NULL
            END
        WHERE id = ?
        """,
        (
            status,
            resolution_note or None,
            status,
            report_id,
        ),
    )

    if cursor.rowcount == 0:
        await db.rollback()
        raise BugReportError("Отчёт не найден.")

    await db.commit()
    return True
