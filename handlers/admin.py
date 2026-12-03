"""Административная панель Spy Bot: безопасная навигация и сводные разделы."""
from __future__ import annotations

import logging
from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.types import CallbackQuery

from config import OWNER_ID
from database.permissions import get_user_roles, has_permission
from database.connection import get_connection
from keyboards.admin import admin_main_keyboard, admin_back_keyboard
from services.support import get_open_tickets
from services.statistics import get_leaderboard

router = Router(name="admin")
logger = logging.getLogger(__name__)


async def is_admin(user_id: int) -> bool:
    if user_id == OWNER_ID:
        return True
    try:
        return bool(await get_user_roles(user_id))
    except Exception:
        logger.exception("Не удалось проверить роль сотрудника")
        return False


async def check_permission(user_id: int, permission: str) -> bool:
    if user_id == OWNER_ID:
        return True
    try:
        return await has_permission(user_id, permission)
    except Exception:
        logger.exception("Ошибка проверки permission=%s user_id=%s", permission, user_id)
        return False


async def deny_access(callback: CallbackQuery) -> None:
    logger.warning("Отказ в админ-доступе user_id=%s callback=%s", callback.from_user.id, callback.data)
    await callback.answer("⛔ Недостаточно прав.", show_alert=True)


async def render_admin_home(callback: CallbackQuery) -> None:
    if not await is_admin(callback.from_user.id):
        await deny_access(callback)
        return
    roles = await get_user_roles(callback.from_user.id)
    role_text = "OWNER" if callback.from_user.id == OWNER_ID else ", ".join(roles)
    await callback.message.edit_text(
        "🛡 <b>Административный центр Spy Bot</b>\n\n"
        f"Твои полномочия: <code>{escape(role_text)}</code>\n"
        "Выбери доступный инструмент:",
        reply_markup=admin_main_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.in_({"menu:admin", "admin:menu", "admin:main", "admin:back"}))
async def admin_home(callback: CallbackQuery) -> None:
    await render_admin_home(callback)



@router.callback_query(F.data == "admin:staff")
async def admin_staff(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "staff.view"):
        await deny_access(callback)
        return
    try:
        db = await get_connection()
        async with db.execute(
            """
            SELECT user_id, role, assigned_at, expires_at, note
            FROM staff_role_assignments
            WHERE is_active = 1
              AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)
            ORDER BY role, user_id
            LIMIT 100
            """
        ) as cursor:
            rows = await cursor.fetchall()
        lines = ["🛡 <b>Персонал Spy Bot</b>", ""]
        if not rows:
            lines.append("Назначенных сотрудников нет.")
        else:
            for row in rows:
                lines.append(
                    f"• <code>{row['user_id']}</code> — <b>{escape(row['role'])}</b>"
                    + (f" · до {escape(str(row['expires_at']))}" if row["expires_at"] else "")
                )
        lines.extend([
            "",
            "Назначение роли:",
            "<code>/staffgrant ID ROLE</code>",
            "Снятие роли:",
            "<code>/staffrevoke ID ROLE</code>",
            "",
            "Роли: " + ", ".join(sorted(ROLES - {"OWNER"})),
            "SUPERADMIN не может назначать защищённые роли.",
        ])
        await callback.message.edit_text(
            "\\n".join(lines),
            reply_markup=admin_back_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Ошибка просмотра персонала")
        await callback.answer("Не удалось загрузить персонал.", show_alert=True)


@router.message(Command("staffgrant"))
async def staff_grant_command(message: Message) -> None:
    actor_id = message.from_user.id
    if not await check_permission(actor_id, "staff.manage_admins"):
        await message.answer("⛔ Недостаточно прав.")
        return
    parts = (message.text or "").split()
    if len(parts) != 3 or not parts[1].isdigit():
        await message.answer("Использование: /staffgrant ID ROLE")
        return
    target_id = int(parts[1])
    role = parts[2].upper()
    if role not in ROLES - {"OWNER"}:
        await message.answer("Неизвестная роль.")
        return
    try:
        success = await grant_role(actor_id, target_id, role, note="Назначено через админ-панель")
        await message.answer("✅ Роль назначена." if success else "⛔ Назначение запрещено политикой безопасности.")
    except Exception:
        logger.exception("Ошибка назначения роли")
        await message.answer("Не удалось назначить роль.")


@router.message(Command("staffrevoke"))
async def staff_revoke_command(message: Message) -> None:
    actor_id = message.from_user.id
    if not await check_permission(actor_id, "staff.manage_admins"):
        await message.answer("⛔ Недостаточно прав.")
        return
    parts = (message.text or "").split()
    if len(parts) != 3 or not parts[1].isdigit():
        await message.answer("Использование: /staffrevoke ID ROLE")
        return
    target_id = int(parts[1])
    role = parts[2].upper()
    if role not in ROLES - {"OWNER"}:
        await message.answer("Неизвестная роль.")
        return
    try:
        success = await revoke_role(actor_id, target_id, role)
        await message.answer("✅ Роль снята." if success else "⛔ Снятие запрещено политикой безопасности.")
    except Exception:
        logger.exception("Ошибка снятия роли")
        await message.answer("Не удалось снять роль.")


@router.callback_query(F.data == "admin:support")
async def admin_support(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "support.view"):
        await deny_access(callback)
        return
    try:
        tickets = await get_open_tickets(limit=20)
        lines = ["🎫 <b>Открытые обращения</b>", ""]
        if not tickets:
            lines.append("Активных обращений нет.")
        else:
            for ticket in tickets:
                subject = escape(str(ticket["subject"] or "Без темы"))
                status = escape(str(ticket["status"]))
                lines.append(
                    f"• <b>#{ticket['id']}</b> — {subject}\n"
                    f"  Игрок: <code>{ticket['user_id']}</code> · {status}"
                )
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=admin_back_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Не удалось загрузить обращения")
        await callback.answer("Ошибка загрузки обращений.", show_alert=True)


@router.callback_query(F.data == "admin:statistics")
async def admin_statistics(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "stats.view"):
        await deny_access(callback)
        return
    try:
        db = await get_connection()
        async with db.execute("SELECT COUNT(*) AS total FROM users") as cursor:
            users = (await cursor.fetchone())["total"]
        async with db.execute("SELECT COUNT(*) AS total FROM user_stats") as cursor:
            tracked = (await cursor.fetchone())["total"]
        leaderboard = await get_leaderboard(limit=5)
        lines = [
            "📊 <b>Статистика Spy Bot</b>",
            "",
            f"👥 Зарегистрировано игроков: <b>{users}</b>",
            f"🎮 Профилей игровой статистики: <b>{tracked}</b>",
            "",
            "🏆 <b>Топ-5 по опыту</b>",
        ]
        if leaderboard:
            lines.extend(
                f"{index}. <code>{item.user_id}</code> — "
                f"{item.total_xp} XP · {item.games_played} игр"
                for index, item in enumerate(leaderboard, 1)
            )
        else:
            lines.append("Пока нет игровой статистики.")
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=admin_back_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Не удалось сформировать статистику")
        await callback.answer("Ошибка загрузки статистики.", show_alert=True)
