from __future__ import annotations

from typing import Any

from database import games as game_db
from database import users as user_db


class PlayerManagerError(Exception):
    pass


class PlayerManager:
    async def get_profile(self, user_id: int):
        if user_id <= 0:
            raise ValueError("Invalid user ID")
        return await user_db.get_user_profile(user_id)

    async def register(self, telegram_user) -> bool:
        return await user_db.register_user(telegram_user)

    async def get_room(self, user_id: int):
        return await game_db.get_player_room(user_id)

    async def get_game(self, user_id: int):
        return await game_db.get_player_game(user_id)

    async def is_available(self, user_id: int) -> bool:
        if user_id <= 0:
            return False
        if await user_db.is_user_banned(user_id):
            return False
        if await user_db.is_user_blocked(user_id):
            return False

        room = await self.get_room(user_id)
        if room is not None:
            return False

        game = await self.get_game(user_id)
        return game is None

    async def join_room(self, room_id: int, user_id: int) -> bool:
        if not await self.is_available(user_id):
            return False
        return await game_db.join_room(room_id, user_id)

    async def leave_room(self, room_id: int, user_id: int) -> bool:
        room = await game_db.get_room(room_id)
        if room is None:
            return False
        if room["owner_id"] == user_id:
            raise PlayerManagerError(
                "Организатор должен передать комнату или закрыть её"
            )
        return await game_db.leave_room(room_id, user_id)

    async def set_ready(
        self,
        room_id: int,
        user_id: int,
        is_ready: bool,
    ) -> bool:
        room = await game_db.get_room(room_id)
        if room is None or room["status"] != "waiting":
            return False
        return await game_db.set_player_ready(room_id, user_id, is_ready)

    async def remove_player(
        self,
        room_id: int,
        owner_id: int,
        target_user_id: int,
    ) -> bool:
        if owner_id == target_user_id:
            raise PlayerManagerError("Нельзя исключить самого себя")

        room = await game_db.get_room(room_id)
        if room is None:
            return False
        if room["owner_id"] != owner_id:
            raise PlayerManagerError(
                "Только организатор может исключать игроков"
            )
        if room["status"] != "waiting":
            raise PlayerManagerError(
                "Во время игры исключение недоступно"
            )

        return await game_db.remove_room_player(
            room_id, owner_id, target_user_id
        )

    async def transfer_ownership(
        self,
        room_id: int,
        owner_id: int,
        new_owner_id: int,
    ) -> bool:
        if owner_id == new_owner_id:
            return False

        room = await game_db.get_room(room_id)
        if room is None:
            return False
        if room["owner_id"] != owner_id:
            raise PlayerManagerError(
                "Передать права может только организатор"
            )
        if room["status"] != "waiting":
            return False

        return await game_db.transfer_room_owner(
            room_id, owner_id, new_owner_id
        )

    async def get_room_players(self, room_id: int) -> list[Any]:
        return await game_db.get_room_players(room_id)

    async def get_player_count(self, room_id: int) -> int:
        return len(await self.get_room_players(room_id))

    async def get_ready_count(self, room_id: int) -> int:
        players = await self.get_room_players(room_id)
        return sum(bool(player["is_ready"]) for player in players)

    async def all_players_ready(self, room_id: int) -> bool:
        room = await game_db.get_room(room_id)
        if room is None:
            return False

        players = await self.get_room_players(room_id)
        if len(players) < room["min_players"]:
            return False

        return all(bool(player["is_ready"]) for player in players)

    async def get_public_profile(
        self,
        user_id: int,
    ) -> dict[str, Any] | None:
        profile = await user_db.get_user_profile(user_id)
        if profile is None:
            return None

        if profile["is_private"]:
            return {"user_id": user_id, "is_private": True}

        return {
            "user_id": user_id,
            "username": profile["username"],
            "display_name": profile["display_name"],
            "nickname": profile["nickname"],
            "description": profile["description"],
            "avatar_file_id": profile["avatar_file_id"],
            "is_private": False,
        }


player_manager = PlayerManager()
