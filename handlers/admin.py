"""
Административная панель Spy Bot.
Доступ к каждому разделу проверяется отдельно.
"""

import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery

from config import OWNER_ID
from database.permissions import (
    get_user_roles,
    has_permission,
)
from keyboards.admin import (
    admin_main_keyboard,
    admin_back_keyboard,
)

router = Router(name="admin")
logger = logging.getLogger(__name__)


async def is_admin(user_id: int) -> bool:
    """Проверяет, имеет ли пользователь доступ к админ-панели."""

    if user_id == OWNER_ID:
        return True

    try:
        roles = await get_user_roles(user_id)

        return bool(roles)

    except Exception:
        logger.exception(
            "Ошибка проверки административного доступа: user_id=%s",
            user_id,
        )
        return False


async def check_permission(
    user_id: int,
    permission: str,
) -> bool:
    """Проверяет конкретное разрешение сотрудника."""

    if user_id == OWNER_ID:
        return True

    try:
        return await has_permission(
            user_id,
            permission,
        )

    except Exception:
        logger.exception(
            "Ошибка проверки разрешения %s для user_id=%s",
            permission,
            user_id,
        )
        return False


async def deny_access(callback: CallbackQuery):
    """Отказывает в доступе и записывает попытку."""

    logger.warning(
        "Отказ в доступе к админ-панели: user_id=%s callback=%s",
        callback.from_user.id,
        callback.data,
    )

    await callback.answer(
        "⛔ У тебя нет доступа к этому разделу.",
        show_alert=True,
    )


@router.callback_query(F.data == "menu:admin")
async def open_admin_panel(callback: CallbackQuery):
    """Открывает административную панель."""

    if not await is_admin(callback.from_user.id):
        await deny_access(callback)
        return

    try:
        roles = await get_user_roles(callback.from_user.id)

        role_text = (
            "OWNER"
            if callback.from_user.id == OWNER_ID
            else ", ".join(roles)
        )

        await callback.message.edit_text(
            "🛡 <b>Административная панель</b>\n\n"
            f"Твои роли: <code>{role_text}</code>\n\n"
            "Выбери нужный раздел.",
            reply_markup=admin_main_keyboard(),
            parse_mode="HTML",
        )

        await callback.answer()

    except Exception:
        logger.exception("Ошибка открытия админ-панели")
        await callback.answer(
            "Не удалось открыть панель.",
            show_alert=True,
        )


@router.callback_query(F.data == "admin:main")
async def admin_main(callback: CallbackQuery):
    """Возвращает на главную страницу админ-панели."""

    if not await is_admin(callback.from_user.id):
        await deny_access(callback)
        return

    await callback.message.edit_text(
        "🛡 <b>Административная панель</b>\n\n"
        "Выбери нужный раздел.",
        reply_markup=admin_main_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:players")
async def admin_players(callback: CallbackQuery):
    """Раздел управления игроками."""

    if not await check_permission(
        callback.from_user.id,
        "players.view",
    ):
        await deny_access(callback)
        return

    await callback.message.edit_text(
        "👥 <b>Управление игроками</b>\n\n"
        "Здесь будет поиск игроков, просмотр профилей "
        "и управление игровыми ограничениями.",
        reply_markup=admin_back_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:staff")
async def admin_staff(callback: CallbackQuery):
    """Раздел управления персоналом."""

    if not await check_permission(
        callback.from_user.id,
        "staff.view",
    ):
        await deny_access(callback)
        return

    await callback.message.edit_text(
        "🛡 <b>Управление персоналом</b>\n\n"
        "Здесь будут назначения ролей, разрешения "
        "и управление сотрудниками.\n\n"
        "Защищённые роли доступны только OWNER.",
        reply_markup=admin_back_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:support")
async def admin_support(callback: CallbackQuery):
    """Раздел обращений пользователей."""

    if not await check_permission(
        callback.from_user.id,
        "support.view",
    ):
        await deny_access(callback)
        return

    await callback.message.edit_text(
        "🎫 <b>Обращения пользователей</b>\n\n"
        "Здесь будет список тикетов и управление обращениями.",
        reply_markup=admin_back_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:payments")
async def admin_payments(callback: CallbackQuery):
    """Раздел платежей."""

    if not await check_permission(
        callback.from_user.id,
        "payments.view",
    ):
        await deny_access(callback)
        return

    await callback.message.edit_text(
        "💳 <b>Платежи</b>\n\n"
        "Здесь будут проверка переводов, история платежей "
        "и обработка возвратов.",
        reply_markup=admin_back_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:economy")
async def admin_economy(callback: CallbackQuery):
    """Раздел игровой экономики."""

    if not await check_permission(
        callback.from_user.id,
        "economy.view",
    ):
        await deny_access(callback)
        return

    await callback.message.edit_text(
        "💰 <b>Игровая экономика</b>\n\n"
        "Здесь будет управление шпинами, карточками "
        "и экономическими операциями.",
        reply_markup=admin_back_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:statistics")
async def admin_statistics(callback: CallbackQuery):
    """Раздел статистики."""

    if not await check_permission(
        callback.from_user.id,
        "stats.view",
    ):
        await deny_access(callback)
        return

    await callback.message.edit_text(
        "📊 <b>Статистика проекта</b>\n\n"
        "Здесь будут показатели игроков, игр, активности "
        "и экономики.",
        reply_markup=admin_back_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:audit")
async def admin_audit(callback: CallbackQuery):
    """Раздел журнала административных действий."""

    if not await check_permission(
        callback.from_user.id,
        "audit.view",
    ):
        await deny_access(callback)
        return

    await callback.message.edit_text(
        "📋 <b>Журнал действий</b>\n\n"
        "Здесь будет история административных операций "
        "с указанием исполнителя, времени и результата.",
        reply_markup=admin_back_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:back")
async def admin_back(callback: CallbackQuery):
    """Возвращает на главную страницу панели."""

    if not await is_admin(callback.from_user.id):
        await deny_access(callback)
        return

    await callback.message.edit_text(
        "🛡 <b>Административная панель</b>",
        reply_markup=admin_main_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()
