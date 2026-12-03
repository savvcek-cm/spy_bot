"""Публичные экспорты реально используемых клавиатур Spy Bot.

Импорты ленивые, чтобы избежать циклической загрузки модулей.
"""
from importlib import import_module

_EXPORTS = {
    "main_menu_keyboard": "keyboards.main_menu",
    "back_to_menu_keyboard": "keyboards.main_menu",
    "play_menu_keyboard": "keyboards.group_game",
    "room_creation_confirmation_keyboard": "keyboards.group_game",
    "room_actions_keyboard": "keyboards.group_game",
    "room_list_keyboard": "keyboards.group_game",
    "game_main_keyboard": "keyboards.private_game",
    "players_keyboard": "keyboards.private_game",
    "vote_confirmation_keyboard": "keyboards.private_game",
    "game_result_keyboard": "keyboards.private_game",
    "profile_keyboard": "keyboards.profile",
    "profile_edit_keyboard": "keyboards.profile",
    "statistics_keyboard": "keyboards.profile",
    "achievements_keyboard": "keyboards.profile",
    "admin_main_keyboard": "keyboards.admin",
    "admin_back_keyboard": "keyboards.admin",
    "settings_keyboard": "keyboards.settings",
    "privacy_keyboard": "keyboards.settings",
}

__all__ = list(_EXPORTS)


def __getattr__(name: str):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module 'keyboards' has no attribute {name!r}")
    module = import_module(module_name)
    value = getattr(module, name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
