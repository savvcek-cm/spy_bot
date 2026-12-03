"""Единая текстовая визуальная система Spy Bot.

Telegram не позволяет задавать собственные цвета/скругления inline-кнопок,
поэтому единый стиль обеспечивается короткими лейблами, символами,
структурой экранов и фирменными текстовыми панелями.
"""
from __future__ import annotations

from html import escape

# Единая палитра и типографика для всех экранов.
BRAND_TITLE = "🕵️ <b>SPY BOT</b>"
BRAND_SUBTITLE = "<i>Операция начинается здесь</i>"
ACCENT = "◆"
MUTED = "▫"
SUCCESS = "🟢"
WARNING = "🟡"
DANGER = "🔴"

# Несколько фаз волнистой рамки для редактируемого lobby-сообщения.
# Символы намеренно простые: Telegram-клиенты отображают их стабильнее,
# чем сложные комбинируемые Unicode-глифы.
WAVE_FRAMES: tuple[tuple[str, str, str], ...] = (
    ("╭∿━━━━━━━━━━━━━━━━━━━━∿╮", "╰∿━━━━━━━━━━━━━━━━━━━━∿╯", "◈"),
    ("╭〜━━━━━━━━━━━━━━━━━━〜╮", "╰〜━━━━━━━━━━━━━━━━━━〜╯", "◇"),
    ("╭∿━━━━━━━━━━━━━━━━━━━━∿╮", "╰∿━━━━━━━━━━━━━━━━━━━━∿╯", "◆"),
    ("╭〜━━━━━━━━━━━━━━━━━━〜╮", "╰〜━━━━━━━━━━━━━━━━━━〜╯", "◈"),
)


def panel(title: str, body: str, *, frame: int = 0) -> str:
    """Оформляет экран единым компактным фирменным блоком."""
    top, bottom, marker = WAVE_FRAMES[frame % len(WAVE_FRAMES)]
    safe_title = escape(title)
    # body уже может содержать доверенную HTML-разметку от вызывающего кода.
    return (
        f"{top}\n"
        f"{BRAND_TITLE}\n"
        f"<b>{marker} {safe_title}</b>\n"
        f"\n{body}\n"
        f"{bottom}"
    )


def progress_bar(current: int, total: int, *, width: int = 10) -> str:
    """Возвращает компактный прогресс готовности без деления на ноль."""
    total = max(1, int(total))
    current = min(max(0, int(current)), total)
    filled = round((current / total) * width)
    return "▰" * filled + "▱" * (width - filled)


def player_name(value: str, *, limit: int = 24) -> str:
    """Безопасно ограничивает и экранирует имя для HTML-сообщения."""
    return escape(str(value).strip()[:limit] or "Игрок")
