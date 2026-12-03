from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path

import aiosqlite

from config import get_database_path, MIGRATIONS_DIR


logger = logging.getLogger(__name__)

# A connection belongs to exactly one asyncio task. This prevents unrelated
# Telegram updates from sharing and accidentally committing each other's
# multi-statement transactions.
_connections: dict[asyncio.Task, aiosqlite.Connection] = {}
_initialized = False


def _migration_number(path: Path) -> int:
    match = re.match(r"^(\d+)_.*\.sql$", path.name)
    if not match:
        raise ValueError(f"Invalid migration filename: {path.name}")
    return int(match.group(1))


def _get_migration_files() -> list[Path]:
    files = sorted(MIGRATIONS_DIR.glob("*.sql"), key=_migration_number)
    versions = [_migration_number(path) for path in files]

    if len(versions) != len(set(versions)):
        raise RuntimeError("Duplicate migration version detected")

    expected = list(range(1, len(versions) + 1))
    if versions != expected:
        raise RuntimeError(
            f"Migration sequence is incomplete: {versions}. Expected: {expected}"
        )

    return files


async def _close_finished_task_connections(current_task: asyncio.Task) -> None:
    """Close connections left behind by completed update/timer tasks."""
    for owner, connection in list(_connections.items()):
        if owner is current_task or not owner.done():
            continue

        _connections.pop(owner, None)
        try:
            await connection.close()
        except Exception:
            logger.exception("Could not close completed task database connection")


async def get_connection() -> aiosqlite.Connection:
    if not _initialized:
        raise RuntimeError("Database is not initialized. Call init_db() first.")

    task = asyncio.current_task()
    if task is None:
        raise RuntimeError("Database access requires an active asyncio task")

    existing = _connections.get(task)
    if existing is not None:
        return existing

    await _close_finished_task_connections(task)

    connection = await aiosqlite.connect(
        str(get_database_path()),
        timeout=5.0,
    )
    connection.row_factory = aiosqlite.Row

    try:
        await connection.execute("PRAGMA foreign_keys = ON")
        await connection.execute("PRAGMA busy_timeout = 5000")
    except Exception:
        await connection.close()
        raise

    _connections[task] = connection
    return connection


async def init_db() -> None:
    global _initialized

    if _initialized:
        return

    database_path = Path(get_database_path())
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = await aiosqlite.connect(str(database_path), timeout=5.0)
    connection.row_factory = aiosqlite.Row

    try:
        await connection.execute("PRAGMA foreign_keys = ON")
        await connection.execute("PRAGMA journal_mode = WAL")
        await connection.execute("PRAGMA busy_timeout = 5000")

        await connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                filename TEXT NOT NULL,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        await connection.commit()

        migration_files = _get_migration_files()

        async with connection.execute("PRAGMA user_version") as cursor:
            row = await cursor.fetchone()
        current_version = int(row[0])

        async with connection.execute(
            """
            SELECT version, filename
            FROM schema_migrations
            ORDER BY version
            """
        ) as cursor:
            applied_rows = await cursor.fetchall()

        applied = {
            int(row["version"]): row["filename"]
            for row in applied_rows
        }

        if current_version > 0:
            for version in range(1, current_version + 1):
                if version not in applied:
                    raise RuntimeError(
                        "Migration history is inconsistent. "
                        f"Version {version} is missing from schema_migrations. "
                        "Do not modify the database manually."
                    )

        for migration_file in migration_files:
            version = _migration_number(migration_file)

            if version <= current_version:
                recorded_filename = applied.get(version)
                if recorded_filename != migration_file.name:
                    raise RuntimeError(
                        f"Migration history mismatch for version {version}: "
                        f"expected {migration_file.name}, found {recorded_filename}"
                    )
                continue

            sql = migration_file.read_text(encoding="utf-8")
            logger.info("Applying migration: %s", migration_file.name)

            try:
                # The explicit BEGIN keeps each migration and its history row
                # in one transaction. executescript starts with this BEGIN.
                await connection.executescript("BEGIN IMMEDIATE;\n" + sql)

                await connection.execute(
                    """
                    INSERT INTO schema_migrations (version, filename)
                    VALUES (?, ?)
                    """,
                    (version, migration_file.name),
                )
                await connection.execute(f"PRAGMA user_version = {version}")
                await connection.commit()

                current_version = version
                applied[version] = migration_file.name
                logger.info("Migration applied: %s", migration_file.name)

            except Exception:
                await connection.rollback()
                logger.exception("Migration failed: %s", migration_file.name)
                raise

        await connection.close()
        _initialized = True
        logger.info("Database initialized: %s", database_path)

    except Exception:
        await connection.close()
        raise


async def close_db() -> None:
    global _initialized

    connections = list(_connections.values())
    _connections.clear()
    _initialized = False

    if connections:
        results = await asyncio.gather(
            *(connection.close() for connection in connections),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, BaseException):
                logger.error("Error while closing database connection: %s", result)

    logger.info("Database connections closed")


async def fetch_one(query: str, parameters: tuple = ()):
    connection = await get_connection()
    async with connection.execute(query, parameters) as cursor:
        return await cursor.fetchone()


async def fetch_all(query: str, parameters: tuple = ()):
    connection = await get_connection()
    async with connection.execute(query, parameters) as cursor:
        return await cursor.fetchall()


async def execute(query: str, parameters: tuple = ()) -> int:
    connection = await get_connection()
    async with connection.execute(query, parameters) as cursor:
        await connection.commit()
        return cursor.rowcount


async def execute_many(query: str, parameters: list[tuple]) -> None:
    connection = await get_connection()
    await connection.executemany(query, parameters)
    await connection.commit()
