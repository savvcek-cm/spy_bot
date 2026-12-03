"""
Неизменяемый журнал действий персонала Spy Bot.
"""

import json
from typing import Any

from database.connection import get_connection


VALID_RESULTS = {"success", "failure", "denied"}


class AuditError(Exception):
    """Ошибка работы с журналом аудита."""


async def log_staff_action(
    actor_id: int,
    action: str,
    actor_role: str | None = None,
    target_id: int | None = None,
    target_type: str | None = None,
    details: dict[str, Any] | str | None = None,
    result: str = "success",
) -> int:
    if not isinstance(actor_id, int) or actor_id <= 0:
        raise AuditError("Некорректный ID исполнителя")

    if not isinstance(action, str) or not action.strip():
        raise AuditError("Не указано действие")

    if result not in VALID_RESULTS:
        raise AuditError("Недопустимый результат действия")

    if isinstance(details, dict):
        details_text = json.dumps(
            details,
            ensure_ascii=False,
            default=str,
        )
    elif isinstance(details, str):
        details_text = details[:10000]
    elif details is None:
        details_text = None
    else:
        raise AuditError("Некорректный формат details")

    db = await get_connection()

    cursor = await db.execute(
        """
        INSERT INTO staff_audit_log (
            actor_id,
            actor_role,
            action,
            target_id,
            target_type,
            details,
            result
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            actor_id,
            actor_role,
            action[:128],
            target_id,
            target_type[:64] if target_type else None,
            details_text,
            result,
        ),
    )

    await db.commit()
    return int(cursor.lastrowid)


async def record_staff_action(
    actor_id: int,
    action: str,
    target_id: int | None = None,
    target_type: str | None = None,
    details: dict[str, Any] | str | None = None,
    result: str = "success",
    actor_role: str | None = None,
) -> int:
    """Совместимый интерфейс для административных обработчиков."""

    return await log_staff_action(
        actor_id=actor_id,
        action=action,
        actor_role=actor_role,
        target_id=target_id,
        target_type=target_type,
        details=details,
        result=result,
    )


async def get_audit_entry(entry_id: int):
    if entry_id <= 0:
        return None

    db = await get_connection()

    async with db.execute(
        "SELECT * FROM staff_audit_log WHERE id = ?",
        (entry_id,),
    ) as cursor:
        return await cursor.fetchone()


async def get_audit_logs(
    actor_id: int | None = None,
    target_id: int | None = None,
    target_type: str | None = None,
    action: str | None = None,
    result: str | None = None,
    limit: int = 50,
    offset: int = 0,
):
    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))

    conditions = []
    params = []

    if actor_id is not None:
        conditions.append("actor_id = ?")
        params.append(actor_id)

    if target_id is not None:
        conditions.append("target_id = ?")
        params.append(target_id)

    if target_type:
        conditions.append("target_type = ?")
        params.append(target_type)

    if action:
        conditions.append("action = ?")
        params.append(action)

    if result:
        if result not in VALID_RESULTS:
            raise AuditError("Недопустимый фильтр результата")
        conditions.append("result = ?")
        params.append(result)

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    db = await get_connection()

    async with db.execute(
        f"""
        SELECT *
        FROM staff_audit_log
        {where}
        ORDER BY id DESC
        LIMIT ? OFFSET ?
        """,
        (*params, limit, offset),
    ) as cursor:
        return await cursor.fetchall()


async def count_audit_logs(
    actor_id: int | None = None,
    target_id: int | None = None,
    result: str | None = None,
) -> int:
    conditions = []
    params = []

    if actor_id is not None:
        conditions.append("actor_id = ?")
        params.append(actor_id)

    if target_id is not None:
        conditions.append("target_id = ?")
        params.append(target_id)

    if result is not None:
        if result not in VALID_RESULTS:
            raise AuditError("Недопустимый результат")
        conditions.append("result = ?")
        params.append(result)

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    db = await get_connection()

    async with db.execute(
        f"""
        SELECT COUNT(*) AS total
        FROM staff_audit_log
        {where}
        """,
        tuple(params),
    ) as cursor:
        row = await cursor.fetchone()

    return int(row["total"])


def format_audit_details(entry) -> str:
    if entry is None:
        return "Нет данных"

    details = entry["details"]

    if not details:
        return "Подробности не указаны"

    try:
        parsed = json.loads(details)
        return json.dumps(
            parsed,
            ensure_ascii=False,
            indent=2,
        )
    except (TypeError, json.JSONDecodeError):
        return str(details)
