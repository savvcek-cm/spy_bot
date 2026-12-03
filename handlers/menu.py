"""Главное меню, рейтинг, коллекция и бонусы Spy Bot."""

import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from keyboards.main_menu import main_menu_keyboard
from keyboards.group_game import play_menu_keyboard
from utils.texts import BOT_WELCOME
from services.statistics import get_leaderboard, get_top_winners
from services.economy import get_user_cards, get_wallet, redeem_promo_code, EconomyError
from database.users import get_user_profile

router = Router(name="main_menu")
logger = logging.getLogger(__name__)


class BonusStates(StatesGroup):
    waiting_for_code = State()


def _back_to_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Главное меню", callback_data="menu:home")
    return builder.as_markup()


@router.callback_query(F.data == "menu:home")
async def return_to_home(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    if callback.message.chat.type in {"group", "supergroup"}:
        await callback.message.edit_text(
            "🕵️ <b>Spy Bot — игровой центр</b>\n\nВыбери действие:",
            reply_markup=play_menu_keyboard(),
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text(
            BOT_WELCOME,
            reply_markup=main_menu_keyboard(callback.from_user.id),
            parse_mode="HTML",
        )
    await callback.answer()


async def _show_leaderboard(callback: CallbackQuery, by_wins: bool = False):
    players = await (get_top_winners(10) if by_wins else get_leaderboard(10))
    if not players:
        text = "🏆 <b>Рейтинг Spy Bot</b>\n\nПока нет игроков с результатами. Сыграй первую партию!"
    else:
        lines = []
        for index, stats in enumerate(players, 1):
            profile = await get_user_profile(stats.user_id)
            nickname = "Игрок"
            if profile:
                nickname = profile["nickname"] or profile["display_name"] or nickname
            score = stats.games_won if by_wins else stats.total_xp
            unit = "побед" if by_wins else "XP"
            lines.append(f"<b>{index}.</b> {nickname} — <b>{score} {unit}</b>")
        title = "по победам" if by_wins else "по опыту"
        text = "🏆 <b>Рейтинг Spy Bot</b>\n"
        text += f"<i>Топ-10 {title}</i>\n\n" + "\n".join(lines)
    builder = InlineKeyboardBuilder()
    builder.button(text="⭐ По опыту", callback_data="leaderboard:xp")
    builder.button(text="🎯 По победам", callback_data="leaderboard:wins")
    builder.button(text="⬅️ Главное меню", callback_data="menu:home")
    builder.adjust(2, 1)
    await callback.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")


@router.callback_query(F.data.in_({"menu:leaderboard", "leaderboard:xp"}))
async def open_xp_leaderboard(callback: CallbackQuery):
    try:
        await _show_leaderboard(callback, by_wins=False)
        await callback.answer()
    except Exception:
        logger.exception("Не удалось открыть рейтинг по опыту")
        await callback.answer("Не удалось загрузить рейтинг.", show_alert=True)


@router.callback_query(F.data == "leaderboard:wins")
async def open_wins_leaderboard(callback: CallbackQuery):
    try:
        await _show_leaderboard(callback, by_wins=True)
        await callback.answer()
    except Exception:
        logger.exception("Не удалось открыть рейтинг по победам")
        await callback.answer("Не удалось загрузить рейтинг.", show_alert=True)


@router.callback_query(F.data == "menu:collection")
async def open_collection(callback: CallbackQuery):
    try:
        cards = await get_user_cards(callback.from_user.id)
        if cards:
            lines = [
                f"▪️ <b>{card['title']}</b> × {card['quantity']}\n{card['description']}"
                for card in cards
            ]
            body = "\n\n".join(lines)
        else:
            body = "У тебя пока нет игровых карточек. Загляни в магазин, чтобы собрать коллекцию."
        builder = InlineKeyboardBuilder()
        builder.button(text="◇ Магазин", callback_data="menu:shop")
        builder.button(text="⬅️ Главное меню", callback_data="menu:home")
        builder.adjust(1)
        await callback.message.edit_text(
            "▣ <b>Твоя коллекция</b>\n\n" + body,
            reply_markup=builder.as_markup(),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Не удалось открыть коллекцию")
        await callback.answer("Не удалось загрузить коллекцию.", show_alert=True)


@router.callback_query(F.data == "menu:bonuses")
async def open_bonuses(callback: CallbackQuery):
    try:
        wallet = await get_wallet(callback.from_user.id)
        builder = InlineKeyboardBuilder()
        builder.button(text="🎟 Активировать промокод", callback_data="bonus:activate")
        builder.button(text="⬅️ Главное меню", callback_data="menu:home")
        builder.adjust(1)
        await callback.message.edit_text(
            "✧ <b>Бонусы Spy Bot</b>\n\n"
            f"Баланс: <b>{wallet['balance']} шпинов</b>\n\n"
            "Введи промокод, чтобы получить начисление.",
            reply_markup=builder.as_markup(),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Не удалось открыть бонусы")
        await callback.answer("Не удалось загрузить бонусы.", show_alert=True)


@router.callback_query(F.data == "bonus:activate")
async def begin_bonus_activation(callback: CallbackQuery, state: FSMContext):
    await state.set_state(BonusStates.waiting_for_code)
    await callback.message.answer("Отправь промокод одним сообщением. Для отмены нажми /cancel.")
    await callback.answer()


@router.message(BonusStates.waiting_for_code)
async def receive_bonus_code(message: Message, state: FSMContext):
    code = (message.text or "").strip()
    if not code or len(code) > 100:
        await message.answer("Промокод должен содержать от 1 до 100 символов.")
        return
    try:
        balance = await redeem_promo_code(message.from_user.id, code)
        await state.clear()
        await message.answer(
            f"✅ Промокод активирован!\nНовый баланс: <b>{balance} шпинов</b>",
            reply_markup=_back_to_menu(),
            parse_mode="HTML",
        )
    except EconomyError as error:
        await message.answer(str(error))
    except Exception:
        logger.exception("Ошибка активации промокода")
        await message.answer("Не удалось активировать промокод. Попробуй позже.")
