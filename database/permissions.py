from __future__ import annotations

from datetime import datetime, timezone

from config import OWNER_ID
from database.connection import get_connection


ROLES = {
    "OWNER",
    "SUPERADMIN",
    "TRUSTED",
    "ADMIN",
    "SUPPORT",
    "PAYMENTS",
    "MODERATOR",
    "TESTER",
}

# Роли, которыми может управлять SUPERADMIN.
# Финансовые и привилегированные роли доступны только OWNER.
SUPERADMIN_MANAGED_ROLES = {
    "ADMIN",
    "SUPPORT",
    "MODERATOR",
    "TESTER",
}

# Роли, которые SUPERADMIN не может изменять у других сотрудников.
PROTECTED_STAFF_ROLES = {
    "OWNER",
    "SUPERADMIN",
    "TRUSTED",
    "PAYMENTS",
}

DEFAULT_ROLE_PERMISSIONS = {
    "SUPERADMIN": {
        "players.view",
        "players.search",
        "players.inspect",
        "players.block",
        "players.unblock",
        "support.view",
        "support.reply",
        "support.assign",
        "support.close",
        "payments.view",
        "economy.view",
        "moderation.view",
        "moderation.action",
        "prefixes.view",
        "stats.view",
        "audit.view",
        "bugs.view",
        "bugs.manage",
        "staff.view",
        "staff.manage_admins",
        "staff.manage_trusted",
        "beta.manage",
    },
    "TRUSTED": {
        "players.view",
        "players.search",
        "players.inspect",
        "support.view",
        "support.reply",
        "support.assign",
        "moderation.view",
        "moderation.action",
        "prefixes.view",
        "stats.view",
        "audit.view",
        "bugs.view",
        "bugs.manage",
    },
    "ADMIN": {
        "players.view",
        "players.search",
        "support.view",
        "support.reply",
        "moderation.view",
        "moderation.action",
        "stats.view",
        "bugs.view",
    },
    "SUPPORT": {
        "players.view",
        "players.search",
        "support.view",
        "support.reply",
        "support.assign",
        "support.close",
    },
    "PAYMENTS": {
        "players.view",
        "players.search",
        "payments.view",
        "payments.verify",
        "payments.create_promo",
        "economy.view",
    },
    "MODERATOR": {
        "players.view",
        "players.search",
        "moderation.view",
        "moderation.action",
    },
    "TESTER": {
        "bugs.view",
    },
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _active_roles(user_id: int) -> set[str]:
    db = await get_connection()

    async with db.execute(
        """
        SELECT role
        FROM staff_role_assignments
        WHERE user_id = ?
          AND is_active = 1
          AND (
              expires_at IS NULL
              OR expires_at > ?
          )
        """,
        (user_id, _now()),
    ) as cursor:
        rows = await cursor.fetchall()

    return {row["role"] for row in rows}


async def _audit(
    actor_id: int,
    action: str,
    target_id: int | None = None,
    target_type: str | None = None,
    details: str | None = None,
    result: str = "success",
) -> None:
    db = await get_connection()

    if actor_id == OWNER_ID:
        actor_role = "OWNER"
    else:
        roles = await _active_roles(actor_id)
        actor_role = ",".join(sorted(roles)) or None

    await db.execute(
        """
        INSERT INTO staff_audit_log (
            actor_id,
            actor_role,
            action,
            target_id,
            target_type,
            details,
            result
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            actor_id,
            actor_role,
            action,
            target_id,
            target_type,
            details,
            result,
        ),
    )


async def _deny(
    actor_id: int,
    action: str,
    target_id: int | None = None,
    details: str | None = None,
) -> bool:
    db = await get_connection()

    await _audit(
        actor_id,
        action,
        target_id,
        "staff",
        details,
        "denied",
    )

    await db.commit()
    return False


async def initialize_permissions() -> None:
    if OWNER_ID <= 0:
        raise RuntimeError("OWNER_ID is not configured")

    db = await get_connection()

    await db.execute(
        """
        INSERT OR IGNORE INTO protected_owners (user_id)
        VALUES (?)
        """,
        (OWNER_ID,),
    )

    await db.execute(
        """
        INSERT OR IGNORE INTO staff_role_assignments (
            user_id,
            role,
            assigned_by
        )
        VALUES (?, 'OWNER', ?)
        """,
        (OWNER_ID, OWNER_ID),
    )

    for role, permission_codes in DEFAULT_ROLE_PERMISSIONS.items():
        for code in permission_codes:
            await db.execute(
                """
                INSERT OR IGNORE INTO role_permissions (
                    role,
                    permission_code
                )
                VALUES (?, ?)
                """,
                (role, code),
            )

    await db.commit()


async def get_user_roles(user_id: int) -> list[str]:
    if user_id == OWNER_ID:
        return ["OWNER"]

    return sorted(await _active_roles(user_id))


async def has_role(user_id: int, role: str) -> bool:
    role = role.upper()

    if role not in ROLES:
        return False

    if role == "OWNER":
        return user_id == OWNER_ID

    if user_id == OWNER_ID:
        return True

    return role in await _active_roles(user_id)


async def has_permission(
    user_id: int,
    permission_code: str,
) -> bool:
    if user_id == OWNER_ID:
        return True

    db = await get_connection()

    async with db.execute(
        """
        SELECT is_allowed
        FROM staff_custom_permissions
        WHERE user_id = ?
          AND permission_code = ?
          AND (
              expires_at IS NULL
              OR expires_at > ?
          )
        """,
        (user_id, permission_code, _now()),
    ) as cursor:
        custom = await cursor.fetchone()

    if custom is not None:
        return bool(custom["is_allowed"])

    roles = await _active_roles(user_id)

    if not roles:
        return False

    placeholders = ",".join("?" for _ in roles)

    async with db.execute(
        f"""
        SELECT 1
        FROM role_permissions
        WHERE permission_code = ?
          AND role IN ({placeholders})
        LIMIT 1
        """,
        (permission_code, *sorted(roles)),
    ) as cursor:
        return await cursor.fetchone() is not None


async def get_user_permissions(user_id: int) -> set[str]:
    db = await get_connection()

    if user_id == OWNER_ID:
        async with db.execute(
            "SELECT code FROM permissions"
        ) as cursor:
            rows = await cursor.fetchall()

        return {row["code"] for row in rows}

    roles = await _active_roles(user_id)
    permissions: set[str] = set()

    if roles:
        placeholders = ",".join("?" for _ in roles)

        async with db.execute(
            f"""
            SELECT DISTINCT permission_code
            FROM role_permissions
            WHERE role IN ({placeholders})
            """,
            tuple(sorted(roles)),
        ) as cursor:
            rows = await cursor.fetchall()

        permissions.update(
            row["permission_code"] for row in rows
        )

    async with db.execute(
        """
        SELECT permission_code, is_allowed
        FROM staff_custom_permissions
        WHERE user_id = ?
          AND (
              expires_at IS NULL
              OR expires_at > ?
          )
        """,
        (user_id, _now()),
    ) as cursor:
        custom_rows = await cursor.fetchall()

    for row in custom_rows:
        if row["is_allowed"]:
            permissions.add(row["permission_code"])
        else:
            permissions.discard(row["permission_code"])

    return permissions


async def _can_superadmin_manage(actor_id: int) -> bool:
    if actor_id == OWNER_ID:
        return True

    if not await has_role(actor_id, "SUPERADMIN"):
        return False

    return await has_permission(
        actor_id,
        "staff.manage_admins",
    )


async def _can_modify_target(
    actor_id: int,
    target_id: int,
) -> bool:
    if actor_id == OWNER_ID:
        return True

    target_roles = await _active_roles(target_id)

    # SUPERADMIN не может менять роли сотрудников,
    # у которых есть защищённые полномочия.
    if target_roles & PROTECTED_STAFF_ROLES:
        return False

    return True


async def grant_role(
    actor_id: int,
    user_id: int,
    role: str,
    expires_at: str | None = None,
    note: str | None = None,
) -> bool:
    role = role.upper()

    if role not in ROLES or role == "OWNER":
        return await _deny(
            actor_id,
            "staff.role.grant.denied",
            user_id,
            f"Invalid or protected role: {role}",
        )

    if user_id <= 0 or user_id == OWNER_ID:
        return await _deny(
            actor_id,
            "staff.role.grant.denied",
            user_id,
            "Invalid target or protected owner",
        )

    if actor_id <= 0 or actor_id == user_id:
        return await _deny(
            actor_id,
            "staff.role.grant.denied",
            user_id,
            "Invalid actor or self-assignment",
        )

    if actor_id != OWNER_ID:
        if role not in SUPERADMIN_MANAGED_ROLES:
            return await _deny(
                actor_id,
                "staff.role.grant.denied",
                user_id,
                f"Role requires OWNER approval: {role}",
            )

        if not await _can_superadmin_manage(actor_id):
            return await _deny(
                actor_id,
                "staff.role.grant.denied",
                user_id,
                "SUPERADMIN permission required",
            )

        if not await _can_modify_target(actor_id, user_id):
            return await _deny(
                actor_id,
                "staff.role.grant.denied",
                user_id,
                "Target has protected staff privileges",
            )

    db = await get_connection()

    await db.execute(
        """
        INSERT INTO staff_role_assignments (
            user_id,
            role,
            assigned_by,
            expires_at,
            note,
            is_active
        )
        VALUES (?, ?, ?, ?, ?, 1)
        ON CONFLICT(user_id, role)
        DO UPDATE SET
            assigned_by = excluded.assigned_by,
            assigned_at = CURRENT_TIMESTAMP,
            expires_at = excluded.expires_at,
            note = excluded.note,
            is_active = 1
        """,
        (user_id, role, actor_id, expires_at, note),
    )

    await _audit(
        actor_id,
        "staff.role.granted",
        user_id,
        "staff",
        f"role={role}; expires_at={expires_at}; note={note}",
    )

    await db.commit()
    return True


async def revoke_role(
    actor_id: int,
    user_id: int,
    role: str,
) -> bool:
    role = role.upper()

    if role not in ROLES or role == "OWNER":
        return await _deny(
            actor_id,
            "staff.role.revoke.denied",
            user_id,
            f"Invalid or protected role: {role}",
        )

    if user_id <= 0 or user_id == OWNER_ID:
        return await _deny(
            actor_id,
            "staff.role.revoke.denied",
            user_id,
            "Invalid target or protected owner",
        )

    if actor_id <= 0 or actor_id == user_id:
        return await _deny(
            actor_id,
            "staff.role.revoke.denied",
            user_id,
            "Invalid actor or self-revocation",
        )

    if actor_id != OWNER_ID:
        if role not in SUPERADMIN_MANAGED_ROLES:
            return await _deny(
                actor_id,
                "staff.role.revoke.denied",
                user_id,
                f"Role requires OWNER approval: {role}",
            )

        if not await _can_superadmin_manage(actor_id):
            return await _deny(
                actor_id,
                "staff.role.revoke.denied",
                user_id,
                "SUPERADMIN permission required",
            )

        if not await _can_modify_target(actor_id, user_id):
            return await _deny(
                actor_id,
                "staff.role.revoke.denied",
                user_id,
                "Target has protected staff privileges",
            )

    db = await get_connection()

    async with db.execute(
        """
        SELECT id
        FROM staff_role_assignments
        WHERE user_id = ?
          AND role = ?
          AND is_active = 1
        """,
        (user_id, role),
    ) as cursor:
        existing = await cursor.fetchone()

    if existing is None:
        return await _deny(
            actor_id,
            "staff.role.revoke.denied",
            user_id,
            f"Role not active: {role}",
        )

    await db.execute(
        """
        UPDATE staff_role_assignments
        SET is_active = 0
        WHERE user_id = ?
          AND role = ?
        """,
        (user_id, role),
    )

    await _audit(
        actor_id,
        "staff.role.revoked",
        user_id,
        "staff",
        f"role={role}",
    )

    await db.commit()
    return True


async def set_custom_permission(
    actor_id: int,
    user_id: int,
    permission_code: str,
    allowed: bool,
    expires_at: str | None = None,
    note: str | None = None,
) -> bool:
    if actor_id != OWNER_ID:
        return await _deny(
            actor_id,
            "staff.permission.change.denied",
            user_id,
            "Only OWNER can change individual permissions",
        )

    if user_id <= 0 or user_id == OWNER_ID:
        return await _deny(
            actor_id,
            "staff.permission.change.denied",
            user_id,
            "Invalid target or protected owner",
        )

    db = await get_connection()

    async with db.execute(
        "SELECT code FROM permissions WHERE code = ?",
        (permission_code,),
    ) as cursor:
        exists = await cursor.fetchone()

    if exists is None:
        return await _deny(
            actor_id,
            "staff.permission.change.denied",
            user_id,
            f"Unknown permission: {permission_code}",
        )

    await db.execute(
        """
        INSERT INTO staff_custom_permissions (
            user_id,
            permission_code,
            granted_by,
            expires_at,
            is_allowed,
            note
        )
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id, permission_code)
        DO UPDATE SET
            granted_by = excluded.granted_by,
            granted_at = CURRENT_TIMESTAMP,
            expires_at = excluded.expires_at,
            is_allowed = excluded.is_allowed,
            note = excluded.note
        """,
        (
            user_id,
            permission_code,
            actor_id,
            expires_at,
            int(allowed),
            note,
        ),
    )

    await _audit(
        actor_id,
        "staff.permission.changed",
        user_id,
        "staff",
        (
            f"permission={permission_code}; "
            f"allowed={allowed}; "
            f"expires_at={expires_at}; "
            f"note={note}"
        ),
    )

    await db.commit()
    return True


async def remove_custom_permission(
    actor_id: int,
    user_id: int,
    permission_code: str,
) -> bool:
    if actor_id != OWNER_ID:
        return await _deny(
            actor_id,
            "staff.permission.remove.denied",
            user_id,
            "Only OWNER can remove individual permissions",
        )

    if user_id <= 0 or user_id == OWNER_ID:
        return await _deny(
            actor_id,
            "staff.permission.remove.denied",
            user_id,
            "Invalid target or protected owner",
        )

    db = await get_connection()

    async with db.execute(
        """
        SELECT id
        FROM staff_custom_permissions
        WHERE user_id = ?
          AND permission_code = ?
        """,
        (user_id, permission_code),
    ) as cursor:
        existing = await cursor.fetchone()

    if existing is None:
        return await _deny(
            actor_id,
            "staff.permission.remove.denied",
            user_id,
            f"Permission not found: {permission_code}",
        )

    await db.execute(
        """
        DELETE FROM staff_custom_permissions
        WHERE user_id = ?
          AND permission_code = ?
        """,
        (user_id, permission_code),
    )

    await _audit(
        actor_id,
        "staff.permission.removed",
        user_id,
        "staff",
        f"permission={permission_code}",
    )

    await db.commit()
    return True



async def grant_custom_permission(
    actor_id: int,
    user_id: int,
    permission_code: str,
    expires_at: str | None = None,
    note: str | None = None,
) -> bool:
    """Совместимый публичный API: выдать индивидуальное разрешение."""
    return await set_custom_permission(
        actor_id=actor_id,
        user_id=user_id,
        permission_code=permission_code,
        allowed=True,
        expires_at=expires_at,
        note=note,
    )


async def revoke_custom_permission(
    actor_id: int,
    user_id: int,
    permission_code: str,
) -> bool:
    """Совместимый публичный API: удалить индивидуальное разрешение."""
    return await remove_custom_permission(
        actor_id=actor_id,
        user_id=user_id,
        permission_code=permission_code,
    )
