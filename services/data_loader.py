from __future__ import annotations

import json
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


class DataLoadingError(Exception):
    """Ошибка загрузки игровых данных."""


def load_json(filename: str) -> Any:
    if not filename.endswith(".json"):
        raise DataLoadingError("Разрешены только JSON-файлы.")

    path = DATA_DIR / filename

    if not path.is_file():
        raise DataLoadingError(
            f"Файл игровых данных не найден: {filename}"
        )

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError as error:
        raise DataLoadingError(
            f"Ошибка JSON в {filename}: {error}"
        ) from error
    except OSError as error:
        raise DataLoadingError(
            f"Не удалось прочитать {filename}: {error}"
        ) from error


def load_categories() -> Any:
    return load_json("categories.json")


def load_locations() -> Any:
    return load_json("locations.json")


def load_questions() -> Any:
    return load_json("questions.json")


def load_achievements() -> list[dict[str, Any]]:
    data = load_json("achievements.json")

    if isinstance(data, dict):
        achievements = data.get("achievements")
    else:
        achievements = data

    if not isinstance(achievements, list):
        raise DataLoadingError(
            "В achievements.json должен находиться список достижений."
        )

    required_fields = {
        "achievement_id",
        "title",
        "description",
    }

    seen_ids: set[str] = set()

    for index, achievement in enumerate(achievements):
        if not isinstance(achievement, dict):
            raise DataLoadingError(
                f"Достижение №{index + 1} имеет неверный формат."
            )

        missing = required_fields - achievement.keys()

        if missing:
            raise DataLoadingError(
                f"В достижении №{index + 1} отсутствуют поля: "
                f"{', '.join(sorted(missing))}"
            )

        achievement_id = str(
            achievement["achievement_id"]
        ).strip()

        if not achievement_id:
            raise DataLoadingError(
                f"У достижения №{index + 1} пустой ID."
            )

        if achievement_id in seen_ids:
            raise DataLoadingError(
                f"Повторяется ID достижения: {achievement_id}"
            )

        seen_ids.add(achievement_id)

    return achievements


def load_all_game_data() -> dict[str, Any]:
    return {
        "categories": load_categories(),
        "locations": load_locations(),
        "questions": load_questions(),
        "achievements": load_achievements(),
    }
