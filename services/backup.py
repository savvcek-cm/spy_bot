from __future__ import annotations

import asyncio
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from config import get_database_path


class BackupError(Exception):
    """Ошибка резервного копирования."""


BASE_DIR = Path(__file__).resolve().parent.parent
BACKUP_DIR = BASE_DIR / "backups"


def _get_source_path() -> Path:
    path = Path(get_database_path())

    if not path.is_absolute():
        path = BASE_DIR / path

    return path


def _create_backup_sync(destination: Path) -> Path:
    source = _get_source_path()

    if not source.is_file():
        raise BackupError("Файл базы данных не найден.")

    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    source_connection = sqlite3.connect(
        str(source),
        timeout=30,
    )

    destination_connection = sqlite3.connect(
        str(destination),
        timeout=30,
    )

    try:
        source_connection.backup(destination_connection)

        result = destination_connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        if not result or result[0] != "ok":
            raise BackupError(
                "Проверка резервной копии не пройдена."
            )

    finally:
        destination_connection.close()
        source_connection.close()

    return destination


async def create_backup() -> Path:
    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )

    destination = (
        BACKUP_DIR / f"spy_bot_{timestamp}.db"
    )

    try:
        return await asyncio.to_thread(
            _create_backup_sync,
            destination,
        )
    except BackupError:
        raise
    except Exception as error:
        raise BackupError(
            f"Не удалось создать резервную копию: {error}"
        ) from error


async def restore_backup(
    backup_path: str | Path,
) -> bool:
    source = Path(backup_path).resolve()

    try:
        source.relative_to(BACKUP_DIR.resolve())
    except ValueError:
        raise BackupError(
            "Разрешено восстанавливать только копии из папки backups."
        )

    if not source.is_file():
        raise BackupError("Резервная копия не найдена.")

    destination = _get_source_path()

    def _restore_sync() -> None:
        check_connection = sqlite3.connect(str(source))

        try:
            result = check_connection.execute(
                "PRAGMA integrity_check"
            ).fetchone()

            if not result or result[0] != "ok":
                raise BackupError(
                    "Резервная копия повреждена."
                )
        finally:
            check_connection.close()

        destination.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        if destination.exists():
            raise BackupError(
                "Перед восстановлением необходимо закрыть соединение с базой."
            )

        source_connection = sqlite3.connect(str(source))
        destination_connection = sqlite3.connect(
            str(destination)
        )

        try:
            source_connection.backup(
                destination_connection
            )
        finally:
            destination_connection.close()
            source_connection.close()

    try:
        await asyncio.to_thread(_restore_sync)
        return True
    except BackupError:
        raise
    except Exception as error:
        raise BackupError(
            f"Не удалось восстановить базу: {error}"
        ) from error


async def list_backups() -> list[Path]:
    def _list() -> list[Path]:
        if not BACKUP_DIR.exists():
            return []

        return sorted(
            BACKUP_DIR.glob("spy_bot_*.db"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )

    return await asyncio.to_thread(_list)


async def delete_backup(
    backup_path: str | Path,
) -> bool:
    target = Path(backup_path).resolve()

    try:
        target.relative_to(BACKUP_DIR.resolve())
    except ValueError:
        raise BackupError(
            "Нельзя удалять файлы вне папки резервных копий."
        )

    if not target.is_file():
        raise BackupError("Резервная копия не найдена.")

    if target.name == _get_source_path().name:
        raise BackupError(
            "Нельзя удалить основную базу данных."
        )

    await asyncio.to_thread(target.unlink)
    return True
