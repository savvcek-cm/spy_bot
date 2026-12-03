"""Административная панель Spy Bot: безопасная навигация и сводные разделы."""
from __future__ import annotations

import logging
from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import OWNER_ID
from database.permissions import get_user_roles, has_permission, grant_role, revoke_role, ROLES
from database.connection import get_connection
from keyboards.admin import admin_main_keyboard, admin_back_keyboard
from services.support import (
    get_open_tickets, get_ticket, get_ticket_messages,
    add_ticket_message, assign_ticket, change_ticket_status,
)
from services.statistics import get_leaderboard
from database.users import get_user_profile, set_user_blocked
from services.audit import record_staff_action

router = Router(name="admin")
logger = logging.getLogger(__name__)


class SupportReplyStates(StatesGroup):
    waiting_message = State()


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
            "\n".join(lines),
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



@router.callback_query(F.data == "admin:players")
async def admin_players(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "players.view"):
        await deny_access(callback)
        return
    await callback.message.edit_text(
        "👥 <b>Управление игроками</b>\\n\\n"
        "Открой профиль по Telegram ID командой:\\n"
        "<code>/player 123456789</code>",
        reply_markup=admin_back_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(Command("player"))
async def admin_player_lookup(message: Message) -> None:
    if not await check_permission(message.from_user.id, "players.view"):
        await message.answer("⛔ Недостаточно прав.")
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Использование: /player TELEGRAM_ID")
        return
    user_id = int(parts[1])
    profile = await get_user_profile(user_id)
    if profile is None:
        await message.answer("Игрок не найден.")
        return
    display = escape(str(profile["display_name"] or profile["first_name"] or "Без имени"))
    nickname = escape(str(profile["nickname"] or "не задан"))
    username = escape("@" + profile["username"]) if profile["username"] else "не указан"
    lines = [
        f"👤 <b>Игрок {user_id}</b>",
        f"Имя: {display}",
        f"Username: {username}",
        f"Никнейм: {nickname}",
        f"Регистрация: {escape(str(profile['registered_at']))}",
        f"Заблокирован: {'да' if profile['is_blocked'] else 'нет'}",
        f"Забанен: {'да' if profile['is_banned'] else 'нет'}",
    ]
    builder = InlineKeyboardBuilder()
    if profile["is_blocked"]:
        if await check_permission(message.from_user.id, "players.unblock"):
            builder.button(text="🔓 Разблокировать", callback_data=f"admin:player:unblock:{user_id}")
    elif await check_permission(message.from_user.id, "players.block"):
        builder.button(text="🔒 Заблокировать", callback_data=f"admin:player:block:{user_id}")
    builder.button(text="⬅️ В админ-панель", callback_data="admin:main")
    builder.adjust(1)
    await message.answer("\\n".join(lines), reply_markup=builder.as_markup(), parse_mode="HTML")


@router.callback_query(F.data.startswith("admin:player:block:"))
async def admin_block_player(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "players.block"):
        await deny_access(callback)
        return
    try:
        user_id = int(callback.data.rsplit(":", 1)[1])
        if user_id == OWNER_ID:
            await callback.answer("Нельзя блокировать владельца.", show_alert=True)
            return
        if not await set_user_blocked(user_id, True):
            await callback.answer("Игрок не найден.", show_alert=True)
            return
        await record_staff_action(
            actor_id=callback.from_user.id,
            action="player_blocked",
            target_id=user_id,
            target_type="user",
            result="success",
        )
        await callback.answer("Игрок заблокирован.")
        await callback.message.edit_text(
            f"🔒 Игрок <code>{user_id}</code> заблокирован.",
            reply_markup=admin_back_keyboard(),
            parse_mode="HTML",
        )
    except Exception:
        logger.exception("Ошибка блокировки игрока")
        await callback.answer("Не удалось заблокировать игрока.", show_alert=True)


@router.callback_query(F.data.startswith("admin:player:unblock:"))
async def admin_unblock_player(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "players.unblock"):
        await deny_access(callback)
        return
    try:
        user_id = int(callback.data.rsplit(":", 1)[1])
        if user_id == OWNER_ID:
            await callback.answer("Нельзя менять ограничения владельца.", show_alert=True)
            return
        if not await set_user_blocked(user_id, False):
            await callback.answer("Игрок не найден.", show_alert=True)
            return
        await record_staff_action(
            actor_id=callback.from_user.id,
            action="player_unblocked",
            target_id=user_id,
            target_type="user",
            result="success",
        )
        await callback.answer("Игрок разблокирован.")
        await callback.message.edit_text(
            f"🔓 Игрок <code>{user_id}</code> разблокирован.",
            reply_markup=admin_back_keyboard(),
            parse_mode="HTML",
        )
    except Exception:
        logger.exception("Ошибка разблокировки игрока")
        await callback.answer("Не удалось разблокировать игрока.", show_alert=True)


@router.callback_query(F.data == "admin:support")
async def admin_support(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "support.view"):
        await deny_access(callback)
        return
    try:
        tickets = await get_open_tickets(limit=20)
        lines = ["🎫 <b>Открытые обращения</b>", ""]
        builder = InlineKeyboardBuilder()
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
                builder.button(
                    text=f"Открыть #{ticket['id']}",
                    callback_data=f"admin:ticket:view:{ticket['id']}",
                )
        builder.button(text="⬅️ Назад", callback_data="admin:main")
        builder.adjust(1)
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=builder.as_markup(),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Не удалось загрузить обращения")
        await callback.answer("Ошибка загрузки обращений.", show_alert=True)



@router.callback_query(F.data.startswith("admin:ticket:view:"))
async def admin_ticket_view(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "support.view"):
        await deny_access(callback)
        return
    try:
        ticket_id = int(callback.data.rsplit(":", 1)[1])
        ticket = await get_ticket(ticket_id)
        if ticket is None:
            await callback.answer("Обращение не найдено.", show_alert=True)
            return
        messages = await get_ticket_messages(ticket_id, include_internal=False)
        lines = [
            f"🎫 <b>Обращение #{ticket_id}</b>",
            f"Игрок: <code>{ticket['user_id']}</code>",
            f"Тема: {escape(str(ticket['subject']))}",
            f"Статус: <b>{escape(str(ticket['status']))}</b>",
            "",
        ]
        for item in messages[-8:]:
            sender = "Игрок" if item["sender_type"] == "PLAYER" else "Сотрудник"
            lines.append(f"<b>{sender}:</b> {escape(str(item['message']))}")
        builder = InlineKeyboardBuilder()
        if ticket["status"] != "closed":
            builder.button(text="✉️ Ответить", callback_data=f"admin:ticket:reply:{ticket_id}")
            builder.button(text="👤 Назначить себе", callback_data=f"admin:ticket:assign:{ticket_id}")
            builder.button(text="✅ Решено", callback_data=f"admin:ticket:resolve:{ticket_id}")
            builder.button(text="🔒 Закрыть", callback_data=f"admin:ticket:close:{ticket_id}")
        builder.button(text="⬅️ К обращениям", callback_data="admin:support")
        builder.adjust(1)
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=builder.as_markup(),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Ошибка открытия тикета")
        await callback.answer("Не удалось открыть обращение.", show_alert=True)


@router.callback_query(F.data.startswith("admin:ticket:reply:"))
async def admin_ticket_reply_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not await check_permission(callback.from_user.id, "support.reply"):
        await deny_access(callback)
        return
    ticket_id = int(callback.data.rsplit(":", 1)[1])
    ticket = await get_ticket(ticket_id)
    if ticket is None or ticket["status"] == "closed":
        await callback.answer("Обращение закрыто или не найдено.", show_alert=True)
        return
    await state.clear()
    await state.update_data(ticket_id=ticket_id)
    await state.set_state(SupportReplyStates.waiting_message)
    await callback.message.answer(f"✉️ Отправь ответ для обращения #{ticket_id}.")
    await callback.answer()


@router.message(SupportReplyStates.waiting_message)
async def admin_ticket_reply_send(message: Message, state: FSMContext) -> None:
    if not await check_permission(message.from_user.id, "support.reply"):
        await state.clear()
        await message.answer("⛔ Недостаточно прав.")
        return
    text_value = (message.text or "").strip()
    if not text_value or len(text_value) > 4000:
        await message.answer("Ответ должен содержать от 1 до 4000 символов.")
        return
    data = await state.get_data()
    ticket_id = int(data["ticket_id"])
    ticket = await get_ticket(ticket_id)
    if ticket is None:
        await state.clear()
        await message.answer("Обращение не найдено.")
        return
    try:
        await add_ticket_message(
            ticket_id=ticket_id,
            sender_id=message.from_user.id,
            message=text_value,
            sender_type="STAFF",
        )
        await message.bot.send_message(
            ticket["user_id"],
            f"💬 <b>Ответ поддержки по обращению #{ticket_id}</b>\n\n{escape(text_value)}",
            parse_mode="HTML",
        )
        await state.clear()
        await message.answer("✅ Ответ отправлен пользователю.")
    except Exception:
        logger.exception("Не удалось отправить ответ по тикету %s", ticket_id)
        await message.answer("Не удалось отправить ответ. Проверь, не заблокировал ли пользователь бота.")


@router.callback_query(F.data.startswith("admin:ticket:assign:"))
async def admin_ticket_assign(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "support.assign"):
        await deny_access(callback)
        return
    ticket_id = int(callback.data.rsplit(":", 1)[1])
    try:
        await assign_ticket(ticket_id, callback.from_user.id)
        await callback.answer("Обращение назначено тебе.")
    except Exception:
        logger.exception("Не удалось назначить тикет")
        await callback.answer("Не удалось назначить обращение.", show_alert=True)


@router.callback_query(F.data.startswith("admin:ticket:resolve:"))
async def admin_ticket_resolve(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "support.close"):
        await deny_access(callback)
        return
    ticket_id = int(callback.data.rsplit(":", 1)[1])
    try:
        await change_ticket_status(ticket_id, "resolved")
        await callback.answer("Обращение отмечено решённым.")
        await admin_ticket_view(callback)
    except Exception:
        logger.exception("Не удалось завершить тикет")
        await callback.answer("Не удалось обновить статус.", show_alert=True)


@router.callback_query(F.data.startswith("admin:ticket:close:"))
async def admin_ticket_close(callback: CallbackQuery) -> None:
    if not await check_permission(callback.from_user.id, "support.close"):
        await deny_access(callback)
        return
    ticket_id = int(callback.data.rsplit(":", 1)[1])
    try:
        await change_ticket_status(ticket_id, "closed")
        await callback.answer("Обращение закрыто.")
        await admin_ticket_view(callback)
    except Exception:
        logger.exception("Не удалось закрыть тикет")
        await callback.answer("Не удалось закрыть обращение.", show_alert=True)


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
