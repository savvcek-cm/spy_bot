"""
Проверка и валидация пользовательских данных Spy Bot.
"""

import re
from decimal import Decimal, InvalidOperation
from typing import Optional

from utils.helpers import (
    normalize_nickname,
    normalize_text,
    validate_nickname,
)


MIN_NICKNAME_LENGTH = 2
MAX_NICKNAME_LENGTH = 24

MIN_ROOM_NAME_LENGTH = 3
MAX_ROOM_NAME_LENGTH = 32

MIN_PLAYERS = 3
MAX_PLAYERS = 12

MAX_DESCRIPTION_LENGTH = 300
MAX_SUPPORT_MESSAGE_LENGTH = 2000
MAX_ROOM_CODE_LENGTH = 8

MIN_PAYMENT_AMOUNT = Decimal("1")
MAX_PAYMENT_AMOUNT = Decimal("100000")


def validate_text(
    value: str,
    min_length: int = 1,
    max_length: int = 100,
) -> tuple[bool, str]:
    """Проверяет обычный текст."""

    if not isinstance(value, str):
        return False, "Некорректный формат текста."

    value = normalize_text(value)

    if len(value) < min_length:
        return False, f"Минимальная длина — {min_length} символа."

    if len(value) > max_length:
        return False, f"Максимальная длина — {max_length} символов."

    if not value.strip():
        return False, "Текст не может быть пустым."

    return True, ""


def validate_nickname_input(
    nickname: str,
) -> tuple[bool, str, Optional[str]]:
    """Проверяет игровой никнейм."""

    if not isinstance(nickname, str):
        return False, "Некорректный никнейм.", None

    nickname = normalize_nickname(nickname)

    if not nickname:
        return False, "Никнейм не может быть пустым.", None

    if len(nickname) < MIN_NICKNAME_LENGTH:
        return False, "Никнейм слишком короткий.", None

    if len(nickname) > MAX_NICKNAME_LENGTH:
        return False, (
            f"Никнейм не должен превышать "
            f"{MAX_NICKNAME_LENGTH} символов."
        ), None

    if not validate_nickname(nickname):
        return False, (
            "Используй буквы, цифры, пробелы, "
            "подчёркивание или дефис."
        ), None

    return True, "", nickname


def validate_room_name(
    name: str,
) -> tuple[bool, str, Optional[str]]:
    """Проверяет название игровой комнаты."""

    if not isinstance(name, str):
        return False, "Некорректное название комнаты.", None

    name = normalize_text(name)

    if len(name) < MIN_ROOM_NAME_LENGTH:
        return False, "Название должно содержать минимум 3 символа.", None

    if len(name) > MAX_ROOM_NAME_LENGTH:
        return False, "Название не должно превышать 32 символа.", None

    if not re.fullmatch(r"[\w\s\-а-яА-ЯёЁ]+", name, flags=re.UNICODE):
        return False, "В названии есть недопустимые символы.", None

    return True, "", name


def validate_room_code(
    code: str,
) -> tuple[bool, str, Optional[str]]:
    """Проверяет код комнаты."""

    if not isinstance(code, str):
        return False, "Некорректный код комнаты.", None

    code = code.strip().upper()

    if not re.fullmatch(
        rf"[A-Z0-9]{{{MAX_ROOM_CODE_LENGTH}}}",
        code,
    ):
        return False, "Код комнаты должен состоять из 8 символов.", None

    return True, "", code


def validate_player_count(
    count: object,
) -> tuple[bool, str, Optional[int]]:
    """Проверяет количество игроков."""

    try:
        if isinstance(count, bool):
            raise ValueError

        count = int(count)

    except (TypeError, ValueError):
        return False, "Укажи корректное количество игроков.", None

    if not MIN_PLAYERS <= count <= MAX_PLAYERS:
        return False, (
            f"В комнате должно быть от {MIN_PLAYERS} "
            f"до {MAX_PLAYERS} игроков."
        ), None

    return True, "", count


def validate_description(
    description: str,
) -> tuple[bool, str, Optional[str]]:
    """Проверяет описание профиля."""

    if not isinstance(description, str):
        return False, "Некорректное описание.", None

    description = normalize_text(description)

    if len(description) > MAX_DESCRIPTION_LENGTH:
        return False, (
            f"Описание не должно превышать "
            f"{MAX_DESCRIPTION_LENGTH} символов."
        ), None

    return True, "", description


def validate_support_message(
    message: str,
) -> tuple[bool, str, Optional[str]]:
    """Проверяет сообщение в поддержку."""

    if not isinstance(message, str):
        return False, "Некорректное сообщение.", None

    message = message.strip()

    if len(message) < 5:
        return False, "Сообщение слишком короткое.", None

    if len(message) > MAX_SUPPORT_MESSAGE_LENGTH:
        return False, (
            f"Сообщение не должно превышать "
            f"{MAX_SUPPORT_MESSAGE_LENGTH} символов."
        ), None

    if not message:
        return False, "Сообщение не может быть пустым.", None

    return True, "", message


def validate_payment_amount(
    amount: object,
) -> tuple[bool, str, Optional[Decimal]]:
    """Проверяет сумму платежа."""

    try:
        amount = Decimal(str(amount).replace(",", "."))

    except (InvalidOperation, ValueError, TypeError):
        return False, "Укажи корректную сумму.", None

    if not amount.is_finite():
        return False, "Некорректная сумма.", None

    if amount < MIN_PAYMENT_AMOUNT:
        return False, "Минимальная сумма — 1 рубль.", None

    if amount > MAX_PAYMENT_AMOUNT:
        return False, "Сумма превышает допустимый лимит.", None

    if amount.as_tuple().exponent < -2:
        return False, "Допускается не более двух знаков после запятой.", None

    return True, "", amount.quantize(Decimal("0.01"))


def validate_promo_code(
    code: str,
) -> tuple[bool, str, Optional[str]]:
    """Проверяет формат промокода."""

    if not isinstance(code, str):
        return False, "Некорректный промокод.", None

    code = code.strip().upper()

    if not re.fullmatch(r"[A-Z0-9_-]{4,32}", code):
        return False, (
            "Промокод должен содержать от 4 до 32 символов: "
            "латинские буквы, цифры, дефис или подчёркивание."
        ), None

    return True, "", code


def validate_category(
    category: str,
    allowed_categories: tuple[str, ...] | list[str],
) -> tuple[bool, str]:
    """Проверяет принадлежность категории к разрешённому списку."""

    if not isinstance(category, str):
        return False, "Некорректная категория."

    if category not in allowed_categories:
        return False, "Выбранная категория недоступна."

    return True, ""


def validate_callback_data(
    callback_data: str,
) -> tuple[bool, str]:
    """Проверяет размер callback_data для Telegram."""

    if not isinstance(callback_data, str):
        return False, "Некорректные данные кнопки."

    try:
        size = len(callback_data.encode("utf-8"))
    except UnicodeEncodeError:
        return False, "Некорректная кодировка кнопки."

    if not 1 <= size <= 64:
        return False, "Недопустимая длина данных кнопки."

    return True, ""
