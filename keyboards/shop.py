"""
Клавиатуры магазина Spy Bot.
"""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def shop_main_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="🃏 Карточки и способности",
        callback_data="shop:cards",
    )
    builder.button(
        text="🪙 Купить шпины",
        callback_data="shop:buy_spins",
    )
    builder.button(
        text="🎟 Активировать промокод",
        callback_data="shop:promo",
    )
    builder.button(
        text="💰 Мой баланс",
        callback_data="shop:balance",
    )
    builder.button(
        text="👑 VIP — в разработке",
        callback_data="shop:vip",
    )
    builder.button(
        text="⬅️ Главное меню",
        callback_data="menu:home",
    )

    builder.adjust(1)
    return builder.as_markup()


def card_list_keyboard(
    cards: list[dict],
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for card in cards[:10]:
        card_id = int(card["id"])
        name = str(card.get("name") or "Карточка")
        price = int(card.get("price", 0))

        builder.button(
            text=f"🃏 {name} · {price} шп.",
            callback_data=f"shop:card:{card_id}",
        )

    builder.button(
        text="⬅️ Назад",
        callback_data="menu:shop",
    )

    builder.adjust(1)
    return builder.as_markup()


def card_purchase_keyboard(
    card_id: int,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="🛒 Купить",
        callback_data=f"shop:buy_card:{card_id}",
    )
    builder.button(
        text="⬅️ К карточкам",
        callback_data="shop:cards",
    )

    builder.adjust(1)
    return builder.as_markup()


def purchase_confirmation_keyboard(
    purchase_type: str,
    item_id: int,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="✅ Подтвердить покупку",
        callback_data=f"shop:confirm:{purchase_type}:{item_id}",
    )
    builder.button(
        text="❌ Отмена",
        callback_data="menu:shop",
    )

    builder.adjust(1)
    return builder.as_markup()


def promo_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="🎟 Ввести промокод",
        callback_data="shop:promo:enter",
    )
    builder.button(
        text="⬅️ Назад",
        callback_data="menu:shop",
    )

    builder.adjust(1)
    return builder.as_markup()


def payment_method_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="💳 Перевод",
        callback_data="payment:method:transfer",
    )
    builder.button(
        text="⬅️ Назад",
        callback_data="menu:shop",
    )

    builder.adjust(1)
    return builder.as_markup()
