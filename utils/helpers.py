"""
Общие вспомогательные функции Spy Bot.
"""

import re
import secrets
import string
import unicodedata
from datetime import datetime, timezone
from typing import Any


def generate_room_code(length: int = 6) -> str:
    """Создаёт короткий код комнаты."""
    length = max(4, min(int(length), 10))
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def generate_public_id(length: int = 12) -> str:
    """Создаёт случайный публичный идентификатор."""
    alphabet = string.ascii_lowercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def normalize_text(value: str) -> str:
    """Нормализует текст для сравнения и поиска."""
    value = unicodedata.normalize("NFKC", str(value or ""))
    return " ".join(value.casefold().split())


def normalize_nickname(value: str) -> str:
    """Очищает никнейм, сохраняя кириллицу."""
    value = unicodedata.normalize("NFKC", str(value or ""))
    value = re.sub(r"\s+", " ", value).strip()
    return value


def validate_nickname(value: str) -> bool:
    value = normalize_nickname(value)

    if not 2 <= len(value) <= 24:
        return False

    return bool(re.fullmatch(r"[\wА-Яа-яЁё .-]+", value, re.UNICODE))


def truncate_text(value: str, limit: int = 100) -> str:
    value = str(value or "")
    limit = max(1, int(limit))

    if len(value) <= limit:
        return value

    return value[: limit - 1].rstrip() + "…"


def utc_now() -> str:
    """Текущее время в UTC в ISO-формате."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_int(
    value: Any,
    default: int = 0,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError, OverflowError):
        return default

    if minimum is not None:
        result = max(minimum, result)

    if maximum is not None:
        result = min(maximum, result)

    return result


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value

    if value is None:
        return default

    normalized = str(value).strip().casefold()

    if normalized in {"1", "true", "yes", "on", "да"}:
        return True

    if normalized in {"0", "false", "no", "off", "нет"}:
        return False

    return default


def chunked(
    items: list[Any],
    size: int,
) -> list[list[Any]]:
    """Разбивает список на группы заданного размера."""
    size = max(1, int(size))

    return [
        items[index:index + size]
        for index in range(0, len(items), size)
    ]


def escape_callback_part(value: str) -> str:
    """Удаляет символы, недопустимые в динамических callback-частях."""
    value = str(value or "")
    return re.sub(r"[^a-zA-Z0-9_-]", "", value)
