from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.permissions import has_permission
from services.backup import create_backup, list_backups, BackupError
from services.audit import record_staff_action

router = Router(name="backup_admin")


async def can_manage_backups(user_id: int) -> bool:
    return await has_permission(user_id, "settings.manage")


@router.callback_query(F.data == "admin:backups")
async def show_backups(callback: CallbackQuery):
    if not await can_manage_backups(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    backups = await list_backups()

    builder = InlineKeyboardBuilder()
    builder.button(
        text="📦 Создать резервную копию",
        callback_data="admin:backup:create",
    )
    builder.button(
        text="🔄 Обновить список",
        callback_data="admin:backups",
    )
    builder.button(
        text="↩️ Назад",
        callback_data="admin:menu",
    )
    builder.adjust(1)

    lines = ["📦 **Резервные копии базы данных**\n"]

    if not backups:
        lines.append("Резервных копий пока нет.")
    else:
        for backup in backups[:15]:
            lines.append(f"• `{backup.name}`")

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=builder.as_markup(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:backup:create")
async def create_backup_handler(callback: CallbackQuery):
    staff_id = callback.from_user.id

    if not await can_manage_backups(staff_id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    await callback.answer("Создаю резервную копию…")

    try:
        backup_path = await create_backup()
    except BackupError:
        await callback.message.answer(
            "❌ Не удалось создать резервную копию."
        )
        return

    await record_staff_action(
        actor_id=staff_id,
        action="database_backup_created",
        target_type="database",
        details={"filename": backup_path.name},
        result="success",
    )

    await callback.message.answer(
        "✅ **Резервная копия создана!**\n\n"
        f"Файл: `{backup_path.name}`",
        parse_mode="Markdown",
    )
