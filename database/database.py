"""
Единая точка доступа к базе данных Spy Bot.

Основная логика находится в отдельных модулях:
- connection.py — подключение и миграции;
- users.py — пользователи и профили;
- games.py — комнаты и игровые сессии;
- achievements.py — достижения;
- permissions.py — роли и разрешения.
"""

from database.connection import (
    close_db,
    execute,
    execute_many,
    fetch_all,
    fetch_one,
    get_connection,
    get_database_path,
    init_db,
)

from database.users import (
    get_user,
    get_user_profile,
    is_user_banned,
    is_user_blocked,
    register_user,
    set_profile_privacy,
    set_user_banned,
    set_user_blocked,
    update_description,
    update_nickname,
)

from database.games import (
    add_game_event,
    add_game_players,
    cancel_game,
    close_room,
    create_game,
    create_room,
    eliminate_game_player,
    finish_game,
    get_game,
    get_game_players,
    get_game_votes,
    get_player_game,
    get_player_room,
    get_room,
    get_room_by_code,
    get_room_players,
    join_room,
    leave_room,
    list_public_rooms,
    record_spy_guess,
    record_vote,
    remove_room_player,
    set_game_phase,
    set_player_ready,
    set_room_locked,
    start_game,
    transfer_room_owner,
    update_room_settings,
)

from database.achievements import (
    award_achievement,
    get_achievement,
    get_achievement_progress,
    get_all_achievements,
    get_user_achievements,
    has_achievement,
    initialize_achievements,
    set_achievement_active,
)

from database.permissions import (
    get_user_permissions,
    get_user_roles,
    grant_custom_permission,
    grant_role,
    has_permission,
    has_role,
    initialize_permissions,
    revoke_custom_permission,
    revoke_role,
)


__all__ = [
    # Connection
    "get_connection",
    "get_database_path",
    "init_db",
    "close_db",
    "fetch_one",
    "fetch_all",
    "execute",
    "execute_many",

    # Users
    "register_user",
    "get_user",
    "get_user_profile",
    "update_nickname",
    "update_description",
    "set_profile_privacy",
    "set_user_blocked",
    "set_user_banned",
    "is_user_blocked",
    "is_user_banned",

    # Rooms
    "create_room",
    "get_room",
    "get_room_by_code",
    "get_room_players",
    "get_player_room",
    "list_public_rooms",
    "join_room",
    "leave_room",
    "set_player_ready",
    "set_room_locked",
    "update_room_settings",
    "transfer_room_owner",
    "remove_room_player",
    "close_room",

    # Games
    "create_game",
    "add_game_players",
    "start_game",
    "get_game",
    "get_game_players",
    "get_player_game",
    "set_game_phase",
    "add_game_event",
    "record_vote",
    "get_game_votes",
    "eliminate_game_player",
    "record_spy_guess",
    "finish_game",
    "cancel_game",

    # Achievements
    "initialize_achievements",
    "get_achievement",
    "get_all_achievements",
    "get_user_achievements",
    "has_achievement",
    "award_achievement",
    "get_achievement_progress",
    "set_achievement_active",

    # Permissions
    "initialize_permissions",
    "get_user_roles",
    "get_user_permissions",
    "has_role",
    "has_permission",
    "grant_role",
    "revoke_role",
    "grant_custom_permission",
    "revoke_custom_permission",
]
