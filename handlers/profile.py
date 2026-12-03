import logging
from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database.users import (
    get_user_profile,
    update_description,
    update_nickname,
)
from keyboards.profile import (
    achievements_keyboard,
    profile_edit_keyboard,
    profile_keyboard,
    statistics_keyboard,
)
from services.statistics import get_level_progress, get_statistics
from states.game_states import SettingsStates
from utils.formatting import (
    format_experience,
    format_level,
    format_win_rate,
)
from utils.validators import (
    validate_description,
    validate_nickname_input,
)

router = Router(name="profile")
logger = logging.getLogger(__name__)


async def _show_profile(message, user_id: int, edit: bool = False):
    profile = await get_user_profile(user_id)
    if not profile:
        text = "Профиль не найден."
        if edit:
            await message.edit_text(text)
        else:
            await message.answer(text)
        return

    profile = dict(profile)
    nickname = escape(profile.get("nickname") or "Не указан")
    description = escape(profile.get("description") or "Нет описания")

    text = (
        "👤 <b>Профиль игрока</b>\n\n"
        f"Никнейм: <b>{nickname}</b>\n"
        f"Описание: {description}"
    )
    markup = profile_keyboard(user_id)

    if edit:
        await message.edit_text(text, reply_markup=markup, parse_mode="HTML")
    else:
        await message.answer(text, reply_markup=markup, parse_mode="HTML")


@router.callback_query(F.data == "menu:profile")
async def open_profile(callback: CallbackQuery):
    try:
        await _show_profile(callback.message, callback.from_user.id)
        await callback.answer()
    except Exception:
        logger.exception("Ошибка открытия профиля")
        await callback.answer("Не удалось открыть профиль.", show_alert=True)


@router.callback_query(F.data.startswith("profile:view:"))
async def profile_view(callback: CallbackQuery):
    try:
        user_id = int(callback.data.rsplit(":", 1)[1])
        if user_id != callback.from_user.id:
            await callback.answer("Это не твой профиль.", show_alert=True)
            return
        await _show_profile(callback.message, user_id, edit=True)
        await callback.answer()
    except (ValueError, IndexError):
        await callback.answer("Некорректный профиль.", show_alert=True)


@router.callback_query(F.data == "profile:edit")
async def edit_profile(callback: CallbackQuery):
    await callback.message.edit_text(
        "✏️ <b>Редактирование профиля</b>\n\nВыбери, что изменить:",
        reply_markup=profile_edit_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.in_({"profile:nickname", "profile:edit:nickname"}))
async def begin_nickname_change(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(SettingsStates.nickname)
    await callback.message.answer("Введи новый никнейм (2–24 символа).")
    await callback.answer()


@router.message(SettingsStates.nickname)
async def receive_nickname(message: Message, state: FSMContext):
    valid, error, nickname = validate_nickname_input(message.text or "")
    if not valid:
        await message.answer(f"⚠️ {error}")
        return

    try:
        updated = await update_nickname(message.from_user.id, nickname)
        if not updated:
            await message.answer("Профиль не найден.")
            return

        await state.clear()
        await message.answer(
            f"✅ Никнейм изменён на <b>{escape(nickname)}</b>.",
            reply_markup=profile_keyboard(message.from_user.id),
            parse_mode="HTML",
        )
    except Exception:
        logger.exception("Ошибка изменения никнейма")
        await message.answer("Не удалось изменить никнейм.")


@router.callback_query(F.data.in_({"profile:description", "profile:edit:description"}))
async def begin_description_change(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(SettingsStates.description)
    await callback.message.answer("Напиши описание профиля (до 300 символов).")
    await callback.answer()


@router.message(SettingsStates.description)
async def receive_description(message: Message, state: FSMContext):
    valid, error, description = validate_description(message.text or "")
    if not valid:
        await message.answer(f"⚠️ {error}")
        return

    try:
        updated = await update_description(message.from_user.id, description)
        if not updated:
            await message.answer("Профиль не найден.")
            return

        await state.clear()
        await message.answer(
            "✅ Описание обновлено.",
            reply_markup=profile_keyboard(message.from_user.id),
        )
    except Exception:
        logger.exception("Ошибка изменения описания")
        await message.answer("Не удалось изменить описание.")


@router.callback_query(F.data.startswith("profile:stats"))
async def open_statistics(callback: CallbackQuery):
    try:
        stats = await get_statistics(callback.from_user.id)
        progress = await get_level_progress(callback.from_user.id)

        remaining = max(
            0,
            progress["required_xp"] - progress["current_xp"],
        )
        if progress["is_max_level"]:
            remaining_text = "Максимальный уровень"
        else:
            remaining_text = f"{remaining} XP"

        text = (
            "📊 <b>Твоя статистика</b>\n\n"
            f"🎮 Игр сыграно: <b>{stats.games_played}</b>\n"
            f"🏆 Побед: <b>{stats.games_won}</b>\n"
            f"💀 Поражений: <b>{stats.games_lost}</b>\n"
            f"📈 Процент побед: <b>{format_win_rate(stats.win_rate)}</b>\n"
            f"⭐ Уровень: <b>{format_level(stats.level)}</b>\n"
            f"✨ Опыт: <b>{format_experience(stats.total_xp)}</b>\n"
            f"До следующего уровня: <b>{remaining_text}</b>"
        )
        await callback.message.edit_text(
            text,
            reply_markup=statistics_keyboard(callback.from_user.id),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Ошибка загрузки статистики")
        await callback.answer("Не удалось загрузить статистику.", show_alert=True)


@router.callback_query(F.data.startswith("profile:level:"))
async def open_level(callback: CallbackQuery):
    try:
        progress = await get_level_progress(callback.from_user.id)
        remaining = max(0, progress["required_xp"] - progress["current_xp"])

        text = (
            "🎖 <b>Уровень и ранг</b>\n\n"
            f"Уровень: <b>{progress['level']}</b>\n"
            f"Ранг: <b>{escape(progress['tier'])}</b>\n"
            f"Всего опыта: <b>{progress['total_xp']}</b>\n"
            f"Прогресс уровня: <b>{progress['progress']}%</b>\n"
            f"До следующего уровня: <b>{remaining} XP</b>"
        )
        await callback.message.edit_text(
            text,
            reply_markup=profile_keyboard(callback.from_user.id),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Ошибка загрузки уровня")
        await callback.answer("Не удалось загрузить уровень.", show_alert=True)


@router.callback_query(F.data.startswith("profile:achievements"))
async def open_achievements(callback: CallbackQuery):
    try:
        from database.achievements import get_user_achievements

        achievements = await get_user_achievements(callback.from_user.id)
        if not achievements:
            text = (
                "🏅 <b>Достижения</b>\n\n"
                "Пока нет открытых достижений. Играй, чтобы получить первые награды!"
            )
        else:
            lines = []
            for item in achievements:
                item = dict(item)
                title = escape(str(item.get("title") or "Достижение"))
                description = escape(str(item.get("description") or ""))
                lines.append(f"🏅 <b>{title}</b>\n{description}")
            text = "🏅 <b>Твои достижения</b>\n\n" + "\n\n".join(lines)

        await callback.message.edit_text(
            text,
            reply_markup=achievements_keyboard(
                user_id=callback.from_user.id
            ),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Ошибка загрузки достижений")
        await callback.answer("Не удалось загрузить достижения.", show_alert=True)


@router.callback_query(F.data == "profile:back")
async def profile_back(callback: CallbackQuery):
    await _show_profile(callback.message, callback.from_user.id, edit=True)
    await callback.answer()
