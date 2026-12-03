"""Обратная совместимость публичного API клавиатур Spy Bot.

Экспорты загружаются лениво: импорт одного модуля клавиатур не должен
инициализировать остальные модули и создавать циклические зависимости.
"""

from importlib import import_module

_EXPORTS = {
    "main_menu_keyboard": "keyboards.main_menu",
    "back_to_menu_keyboard": "keyboards.main_menu",
    "cancel_keyboard": "keyboards.main_menu",
    "play_menu_keyboard": "keyboards.group_game",
    "room_actions_keyboard": "keyboards.group_game",
    "room_settings_keyboard": "keyboards.group_game",
    "room_creation_confirmation_keyboard": "keyboards.group_game",
    "room_confirmation_keyboard": "keyboards.group_game",
    "room_list_keyboard": "keyboards.group_game",
    "game_main_keyboard": "keyboards.private_game",
    "players_keyboard": "keyboards.private_game",
    "vote_confirmation_keyboard": "keyboards.private_game",
    "spy_guess_confirmation_keyboard": "keyboards.private_game",
    "game_result_keyboard": "keyboards.private_game",
    "profile_keyboard": "keyboards.profile",
    "profile_edit_keyboard": "keyboards.profile",
    "statistics_keyboard": "keyboards.profile",
    "achievements_keyboard": "keyboards.profile",
    "admin_main_keyboard": "keyboards.admin",
    "admin_back_keyboard": "keyboards.admin",
    "player_actions_keyboard": "keyboards.admin",
    "staff_management_keyboard": "keyboards.admin",
    "staff_role_keyboard": "keyboards.admin",
    "confirmation_keyboard": "keyboards.admin",
    "settings_keyboard": "keyboards.settings",
    "privacy_keyboard": "keyboards.settings",
    "notifications_keyboard": "keyboards.settings",
    "game_settings_keyboard": "keyboards.settings",
    "language_keyboard": "keyboards.settings",
    "support_main_keyboard": "keyboards.support",
    "support_categories_keyboard": "keyboards.support",
    "ticket_actions_keyboard": "keyboards.support",
    "ticket_list_keyboard": "keyboards.support",
    "cancel_support_keyboard": "keyboards.support",
    "shop_main_keyboard": "keyboards.shop",
    "card_list_keyboard": "keyboards.shop",
    "card_purchase_keyboard": "keyboards.shop",
    "purchase_confirmation_keyboard": "keyboards.shop",
    "promo_keyboard": "keyboards.shop",
    "payment_method_keyboard": "keyboards.shop",
}

__all__ = list(_EXPORTS)


def __getattr__(name: str):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module 'keyboards' has no attribute {name!r}")

    module = import_module(module_name)
    try:
        value = getattr(module, name)
    except AttributeError as exc:
        raise AttributeError(
            f"Keyboard export {name!r} is not implemented in {module_name}"
        ) from exc

    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
