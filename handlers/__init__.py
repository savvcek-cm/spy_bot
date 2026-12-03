"""
Обработчики Telegram-бота Spy Bot.
"""

from handlers.start import router as start_router
from handlers.group_game import router as group_game_router
from handlers.private_game import router as private_game_router
from handlers.voting import router as voting_router
from handlers.profile import router as profile_router
from handlers.settings import router as settings_router
from handlers.admin import router as admin_router
from handlers.menu import router as menu_router

from handlers.bug_reports import router as bug_reports_router
from handlers.support import router as support_router
from handlers.audit import router as audit_router
from handlers.prefixes import router as prefixes_router
from handlers.shop import router as shop_router
from handlers.payments import router as payments_router

from handlers.admin_bugs import router as admin_bugs_router
from handlers.admin_payments import router as admin_payments_router
from handlers.promocodes import router as promocodes_router
from handlers.beta_admin import router as beta_admin_router
from handlers.feature_flags import router as feature_flags_router
from handlers.backup_admin import router as backup_admin_router


def get_routers():
    """Возвращает все роутеры бота."""
    return [
        start_router,
        group_game_router,
        private_game_router,
        voting_router,
        profile_router,
        settings_router,
        admin_router,
        menu_router,
        bug_reports_router,
        support_router,
        audit_router,
        prefixes_router,
        shop_router,
        payments_router,
        admin_bugs_router,
        admin_payments_router,
        promocodes_router,
        beta_admin_router,
        feature_flags_router,
        backup_admin_router,
    ]


__all__ = [
    "get_routers", "start_router", "group_game_router", "private_game_router",
    "voting_router", "profile_router", "settings_router", "admin_router",
    "menu_router", "bug_reports_router", "support_router", "audit_router",
    "prefixes_router", "shop_router", "payments_router", "admin_bugs_router",
    "admin_payments_router", "promocodes_router", "beta_admin_router",
    "feature_flags_router", "backup_admin_router",
]
