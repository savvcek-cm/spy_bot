from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path

from config import LOG_FILE, LOG_LEVEL


BASE_DIR = Path(__file__).resolve().parent.parent


def setup_logging() -> logging.Logger:
    log_path = Path(LOG_FILE)

    if not log_path.is_absolute():
        log_path = BASE_DIR / log_path

    log_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    logger = logging.getLogger("spy_bot")
    logger.setLevel(
        getattr(logging, LOG_LEVEL.upper(), logging.INFO)
    )

    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_path,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger


def get_logger(name: str | None = None) -> logging.Logger:
    if name:
        return logging.getLogger(f"spy_bot.{name}")

    return logging.getLogger("spy_bot")


def log_exception(
    message: str,
    error: BaseException | None = None,
) -> None:
    logger = get_logger()

    if error is not None:
        logger.error(
            "%s: %s",
            message,
            error,
            exc_info=(
                type(error),
                error,
                error.__traceback__,
            ),
        )
    else:
        logger.exception(message)


def log_security_event(
    event: str,
    user_id: int | None = None,
    details: str = "",
) -> None:
    logger = get_logger("security")

    logger.warning(
        "SECURITY_EVENT | event=%s | user_id=%s | details=%s",
        event,
        user_id if user_id is not None else "unknown",
        details[:500],
    )


def log_admin_action(
    staff_id: int,
    action: str,
    target_id: int | None = None,
    result: str = "success",
) -> None:
    logger = get_logger("admin")

    logger.info(
        "ADMIN_ACTION | staff_id=%s | action=%s | "
        "target_id=%s | result=%s",
        staff_id,
        action,
        target_id if target_id is not None else "none",
        result,
    )
