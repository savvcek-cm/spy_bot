from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
DATABASE_DIR = BASE_DIR / "database"
MIGRATIONS_DIR = DATABASE_DIR / "migrations"
LOGS_DIR = BASE_DIR / "logs"
BACKUPS_DIR = BASE_DIR / "backups"


# ============================================================
# ENVIRONMENT
# ============================================================

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
BOT_USERNAME = os.getenv("BOT_USERNAME", "").strip().lstrip("@")
BOT_NAME = os.getenv("BOT_NAME", "Spy Bot").strip()

ENVIRONMENT = os.getenv("ENVIRONMENT", "production").strip().lower()
DEBUG = os.getenv("DEBUG", "false").strip().lower() in {
    "1", "true", "yes", "on"
}

if ENVIRONMENT not in {"production", "beta", "test"}:
    ENVIRONMENT = "production"


# ============================================================
# OWNER
# ============================================================

def _read_int(value: str | None, default: int = 0) -> int:
    try:
        return int(value.strip()) if value and value.strip() else default
    except (TypeError, ValueError):
        return default


OWNER_ID = _read_int(os.getenv("OWNER_ID"))


# ============================================================
# STAFF AND TESTERS
# ============================================================

def _read_id_list(value: str | None) -> set[int]:
    result: set[int] = set()

    if not value:
        return result

    for item in value.split(","):
        item = item.strip()

        if not item:
            continue

        try:
            user_id = int(item)
            if user_id > 0:
                result.add(user_id)
        except ValueError:
            continue

    return result


ADMIN_IDS = _read_id_list(os.getenv("ADMIN_IDS"))
TESTER_IDS = _read_id_list(os.getenv("TESTER_IDS"))


def is_owner(user_id: int) -> bool:
    return OWNER_ID > 0 and user_id == OWNER_ID


def is_initial_admin(user_id: int) -> bool:
    return is_owner(user_id) or user_id in ADMIN_IDS


def is_initial_tester(user_id: int) -> bool:
    return user_id in TESTER_IDS


# ============================================================
# DATABASE
# ============================================================

ENVIRONMENT_DATABASES = {
    "production": DATA_DIR / "spy_bot.db",
    "beta": DATA_DIR / "spy_bot_beta.db",
    "test": DATA_DIR / "spy_bot_test.db",
}

# Пользовательский путь DATABASE_PATH применяется только
# к production. Beta и test всегда имеют отдельные базы.
_custom_database_path = os.getenv("DATABASE_PATH", "").strip()

if ENVIRONMENT == "production" and _custom_database_path:
    DATABASE_PATH = Path(_custom_database_path)

    if not DATABASE_PATH.is_absolute():
        DATABASE_PATH = BASE_DIR / DATABASE_PATH
else:
    DATABASE_PATH = ENVIRONMENT_DATABASES[ENVIRONMENT]

DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)


def get_database_path() -> Path:
    return DATABASE_PATH


def get_environment() -> str:
    return ENVIRONMENT


def get_owner_id() -> int:
    return OWNER_ID


# ============================================================
# LOGGING
# ============================================================

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper()

LOG_FILE = Path(
    os.getenv("LOG_FILE", "logs/spy_bot.log")
)

if not LOG_FILE.is_absolute():
    LOG_FILE = BASE_DIR / LOG_FILE

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


# ============================================================
# GAME SETTINGS
# ============================================================

MIN_PLAYERS = 3
MAX_PLAYERS = 20

DEFAULT_ROUND_TIME = 8 * 60
MIN_ROUND_TIME = 2 * 60
MAX_ROUND_TIME = 30 * 60

DEFAULT_VOTING_TIME = 60
MAX_SPY_GUESSES = 3

ROOM_CODE_LENGTH = 6


# ============================================================
# ECONOMY
# ============================================================

CURRENCY_NAME = "шпины"
CURRENCY_SHORT_NAME = "шп."

SPIN_PRICE_RUB = 0.30

MIN_PROMO_AMOUNT = 1
MAX_PROMO_AMOUNT = 100_000


# ============================================================
# SUPPORT
# ============================================================

SUPPORT_ENABLED = True
BUG_REPORTS_ENABLED = True

SUPPORT_TICKET_STATUSES = (
    "new",
    "in_progress",
    "waiting",
    "resolved",
    "closed",
)


# ============================================================
# BETA AND TEST ENVIRONMENTS
# ============================================================

BETA_ENABLED = True
TEST_ENVIRONMENT_ENABLED = True


# ============================================================
# SECURITY
# ============================================================

CALLBACK_MAX_LENGTH = 64
ADMIN_ACTION_CONFIRMATION_REQUIRED = True
FINANCIAL_ACTION_CONFIRMATION_REQUIRED = True


# ============================================================
# VALIDATION
# ============================================================

def validate_config() -> None:
    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing. Add it to the .env file."
        )

    if OWNER_ID <= 0:
        raise RuntimeError(
            "OWNER_ID is missing or invalid. "
            "Add your Telegram ID to the .env file."
        )

    # BOT_USERNAME is informational only. The authoritative identity is
    # obtained from Telegram getMe at startup, so a missing/mistyped
    # username must not prevent the bot from starting.
