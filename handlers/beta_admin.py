from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.permissions import has_permission
from services.beta_access import (
    grant_beta_access,
    revoke_beta_access,
    get_beta_users,
)
from services.audit import record_staff_action

router = Router(name="beta_admin")


async def can_manage_beta(user_id: int) -> bool:
    return await has_permission(user_id, "beta.manage")


@router.callback_query(F.data == "admin:beta")
async def show_beta_panel(callback: CallbackQuery):
    if not await can_manage_beta(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    users = await get_beta_users(active_only=True, limit=100)

    builder = InlineKeyboardBuilder()
    builder.button(
        text="➕ Выдать доступ",
        callback_data="admin:beta:grant",
    )
    builder.button(
        text="➖ Отозвать доступ",
        callback_data="admin:beta:revoke",
    )
    builder.button(
        text="↩️ Назад",
        callback_data="admin:menu",
    )
    builder.adjust(1)

    lines = ["🧪 <b>Управление тестировщиками</b>\n"]

    if not users:
        lines.append("Активных тестировщиков пока нет.")
    else:
        for user in users[:30]:
            lines.append(
                f"• <code>{user['user_id']}</code> — активен"
            )

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:beta:grant")
async def ask_beta_user(callback: CallbackQuery):
    if not await can_manage_beta(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    await callback.message.edit_text(
        "Отправь команду:\n"
        "<code>/betagrant 123456789</code>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:beta:revoke")
async def ask_beta_revoke(callback: CallbackQuery):
    if not await can_manage_beta(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    await callback.message.edit_text(
        "Отправь команду:\n"
        "<code>/betarevoke 123456789</code>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(Command("betagrant"))
async def beta_grant_command(message: Message):
    staff_id = message.from_user.id

    if not await can_manage_beta(staff_id):
        await message.answer("Недостаточно прав.")
        return

    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Использование: /betagrant ID")
        return

    target_id = int(parts[1])

    if target_id <= 0:
        await message.answer("Некорректный ID.")
        return

    try:
        await grant_beta_access(
            user_id=target_id,
            granted_by=staff_id,
        )
    except Exception:
        await record_staff_action(
            actor_id=staff_id,
            action="beta_access_granted",
            target_id=target_id,
            target_type="user",
            result="failure",
        )
        await message.answer(
            "Не удалось выдать доступ. Проверь ID пользователя."
        )
        return

    await record_staff_action(
        actor_id=staff_id,
        action="beta_access_granted",
        target_id=target_id,
        target_type="user",
        result="success",
    )

    await message.answer(
        f"✅ Доступ к бета-версии выдан пользователю {target_id}."
    )


@router.message(Command("betarevoke"))
async def beta_revoke_command(message: Message):
    staff_id = message.from_user.id

    if not await can_manage_beta(staff_id):
        await message.answer("Недостаточно прав.")
        return

    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Использование: /betarevoke ID")
        return

    target_id = int(parts[1])

    if target_id <= 0:
        await message.answer("Некорректный ID.")
        return

    try:
        await revoke_beta_access(user_id=target_id)
    except Exception:
        await record_staff_action(
            actor_id=staff_id,
            action="beta_access_revoked",
            target_id=target_id,
            target_type="user",
            result="failure",
        )
        await message.answer("Не удалось отозвать доступ.")
        return

    await record_staff_action(
        actor_id=staff_id,
        action="beta_access_revoked",
        target_id=target_id,
        target_type="user",
        result="success",
    )

    await message.answer(
        f"✅ Доступ к бета-версии отозван у пользователя {target_id}."
    )
