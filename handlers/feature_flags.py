from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import ENVIRONMENT
from database.permissions import has_permission
from services.feature_flags import (
    get_all_feature_flags,
    set_feature_flag,
)
from services.audit import record_staff_action

router = Router(name="feature_flags")


async def can_manage_settings(user_id: int) -> bool:
    return await has_permission(user_id, "settings.manage")


@router.callback_query(F.data == "admin:features")
async def show_feature_flags(callback: CallbackQuery):
    if not await can_manage_settings(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    flags = await get_all_feature_flags(environment=ENVIRONMENT)

    builder = InlineKeyboardBuilder()
    lines = ["⚙️ <b>Управление функциями</b>\n"]

    for flag in flags:
        key = flag["flag_key"]
        enabled = bool(flag["is_enabled"])

        lines.append(
            f"{'🟢' if enabled else '🔴'} <b>{key}</b>\n"
            f"{flag['description'] or 'Без описания'}"
        )

        builder.button(
            text=f"{'Выключить' if enabled else 'Включить'}: {key}",
            callback_data=f"admin:feature:toggle:{key}",
        )

    if not flags:
        lines.append("Функции пока не зарегистрированы.")

    builder.button(
        text="↩️ Назад",
        callback_data="admin:menu",
    )
    builder.adjust(1)

    await callback.message.edit_text(
        "\n\n".join(lines),
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:feature:toggle:"))
async def toggle_feature_flag(callback: CallbackQuery):
    staff_id = callback.from_user.id

    if not await can_manage_settings(staff_id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    key = callback.data.removeprefix("admin:feature:toggle:")

    if not key or len(key) > 100:
        await callback.answer(
            "Некорректный идентификатор.",
            show_alert=True,
        )
        return

    flags = await get_all_feature_flags(environment=ENVIRONMENT)

    current = next(
        (flag for flag in flags if flag["flag_key"] == key),
        None,
    )

    if current is None:
        await callback.answer(
            "Функция не найдена.",
            show_alert=True,
        )
        return

    new_value = not bool(current["is_enabled"])

    try:
        await set_feature_flag(
            flag_key=key,
            description=current["description"] or key,
            is_enabled=new_value,
            staff_id=staff_id,
            environment=ENVIRONMENT,
        )
    except Exception:
        await callback.answer(
            "Не удалось изменить настройку.",
            show_alert=True,
        )
        return

    await record_staff_action(
        actor_id=staff_id,
        action="feature_flag_changed",
        target_type="feature_flag",
        details={
            "flag_key": key,
            "is_enabled": new_value,
            "environment": ENVIRONMENT,
        },
        result="success",
    )

    await callback.answer(
        "Функция включена." if new_value else "Функция выключена."
    )

    await show_feature_flags(callback)
