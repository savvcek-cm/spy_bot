"""
Централизованный интерфейс клавиатур Spy Bot.
"""

from keyboards.main_menu import (
    main_menu_keyboard,
    back_to_menu_keyboard,
    cancel_keyboard,
)

from keyboards.group_game import (
    play_menu_keyboard,
    room_actions_keyboard,
    room_settings_keyboard,
    room_confirmation_keyboard,
    room_list_keyboard,
)

from keyboards.private_game import (
    game_main_keyboard,
    players_keyboard,
    vote_confirmation_keyboard,
    spy_guess_confirmation_keyboard,
    game_result_keyboard,
)

from keyboards.profile import (
    profile_keyboard,
    profile_edit_keyboard,
    statistics_keyboard,
    achievements_keyboard,
)

from keyboards.admin import (
    admin_main_keyboard,
    admin_back_keyboard,
    player_actions_keyboard,
    staff_management_keyboard,
    staff_role_keyboard,
    confirmation_keyboard,
)

from keyboards.settings import (
    settings_keyboard,
    privacy_keyboard,
    notifications_keyboard,
    game_settings_keyboard,
    language_keyboard,
)

from keyboards.support import (
    support_main_keyboard,
    support_categories_keyboard,
    ticket_actions_keyboard,
    ticket_list_keyboard,
    cancel_support_keyboard,
)

from keyboards.shop import (
    shop_main_keyboard,
    card_list_keyboard,
    card_purchase_keyboard,
    purchase_confirmation_keyboard,
    promo_keyboard,
    payment_method_keyboard,
)

__all__ = [
    "main_menu_keyboard",
    "back_to_menu_keyboard",
    "cancel_keyboard",
    "play_menu_keyboard",
    "room_actions_keyboard",
    "room_settings_keyboard",
    "room_confirmation_keyboard",
    "room_list_keyboard",
    "game_main_keyboard",
    "players_keyboard",
    "vote_confirmation_keyboard",
    "spy_guess_confirmation_keyboard",
    "game_result_keyboard",
    "profile_keyboard",
    "profile_edit_keyboard",
    "statistics_keyboard",
    "achievements_keyboard",
    "admin_main_keyboard",
    "admin_back_keyboard",
    "player_actions_keyboard",
    "staff_management_keyboard",
    "staff_role_keyboard",
    "confirmation_keyboard",
    "settings_keyboard",
    "privacy_keyboard",
    "notifications_keyboard",
    "game_settings_keyboard",
    "language_keyboard",
    "support_main_keyboard",
    "support_categories_keyboard",
    "ticket_actions_keyboard",
    "ticket_list_keyboard",
    "cancel_support_keyboard",
    "shop_main_keyboard",
    "card_list_keyboard",
    "card_purchase_keyboard",
    "purchase_confirmation_keyboard",
    "promo_keyboard",
    "payment_method_keyboard",
]
