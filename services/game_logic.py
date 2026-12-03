from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class VoteResult:
    winner_id: int | None
    skipped: bool
    tied: bool
    eliminated: tuple[int, ...]
    votes_count: int


@dataclass(frozen=True)
class GameResult:
    winner: str | None
    reason: str | None


def _valid_players(players: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []

    for player in players:
        user_id = player.get("user_id")

        if not isinstance(user_id, int) or user_id <= 0:
            continue

        if player.get("is_alive", 1):
            result.append(player)

    return result


def get_alive_players(
    players: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Возвращает список игроков, которые ещё участвуют в игре."""

    return _valid_players(players)


def get_alive_count(
    players: Iterable[dict[str, Any]],
) -> int:
    return len(get_alive_players(players))


def get_role_counts(
    players: Iterable[dict[str, Any]],
) -> dict[str, int]:
    """Подсчитывает оставшихся шпионов и мирных."""

    alive = get_alive_players(players)

    return {
        "spies": sum(
            player.get("role") == "spy"
            for player in alive
        ),
        "civilians": sum(
            player.get("role") == "civilian"
            for player in alive
        ),
        "total": len(alive),
    }


def check_winner(
    players: Iterable[dict[str, Any]],
) -> GameResult:
    """
    Проверяет условия победы.

    Мирные побеждают, если шпионов не осталось.
    Шпионы побеждают, если их количество не меньше
    количества мирных игроков.
    """

    counts = get_role_counts(players)

    spies = counts["spies"]
    civilians = counts["civilians"]

    if spies == 0 and civilians > 0:
        return GameResult(
            winner="civilians",
            reason="all_spies_eliminated",
        )

    if spies > 0 and spies >= civilians:
        return GameResult(
            winner="spies",
            reason="spies_reached_parity",
        )

    if spies == 0 and civilians == 0:
        return GameResult(
            winner="draw",
            reason="no_players_remaining",
        )

    return GameResult(
        winner=None,
        reason=None,
    )


def calculate_skip_threshold(alive_players: int) -> int:
    """
    Возвращает минимальное число голосов за пропуск.

    Для пропуска необходимо строго больше половины
    всех живых игроков.
    """

    if alive_players < 1:
        return 0

    return alive_players // 2 + 1


def can_skip_voting(
    skip_votes: int,
    alive_players: int,
) -> bool:
    """Проверяет, набрано ли строгое большинство за пропуск."""

    if skip_votes < 0 or alive_players < 1:
        return False

    return skip_votes >= calculate_skip_threshold(alive_players)


def calculate_vote_result(
    players: Iterable[dict[str, Any]],
    votes: Iterable[dict[str, Any]],
) -> VoteResult:
    """
    Подсчитывает результаты голосования.

    Формат голоса:
    {
        "voter_id": 123,
        "target_id": 456 или None,
        "vote_type": "player" или "skip"
    }

    При ничьей никто не выбывает.
    Голос за пропуск учитывается отдельно.
    """

    alive_players = _valid_players(players)
    alive_ids = {
        player["user_id"]
        for player in alive_players
    }

    valid_votes: dict[int, dict[str, Any]] = {}

    for vote in votes:
        voter_id = vote.get("voter_id")

        if voter_id not in alive_ids:
            continue

        vote_type = vote.get("vote_type", "player")
        target_id = vote.get("target_id")

        if vote_type == "skip":
            valid_votes[voter_id] = {
                "vote_type": "skip",
                "target_id": None,
            }
            continue

        if vote_type != "player":
            continue

        if target_id not in alive_ids:
            continue

        if target_id == voter_id:
            continue

        valid_votes[voter_id] = {
            "vote_type": "player",
            "target_id": target_id,
        }

    skip_votes = sum(
        vote["vote_type"] == "skip"
        for vote in valid_votes.values()
    )

    if can_skip_voting(skip_votes, len(alive_players)):
        return VoteResult(
            winner_id=None,
            skipped=True,
            tied=False,
            eliminated=(),
            votes_count=len(valid_votes),
        )

    player_votes = Counter(
        vote["target_id"]
        for vote in valid_votes.values()
        if vote["vote_type"] == "player"
    )

    if not player_votes:
        return VoteResult(
            winner_id=None,
            skipped=False,
            tied=False,
            eliminated=(),
            votes_count=len(valid_votes),
        )

    highest_votes = max(player_votes.values())

    leaders = [
        user_id
        for user_id, count in player_votes.items()
        if count == highest_votes
    ]

    if len(leaders) > 1:
        return VoteResult(
            winner_id=None,
            skipped=False,
            tied=True,
            eliminated=(),
            votes_count=len(valid_votes),
        )

    target_id = leaders[0]

    return VoteResult(
        winner_id=target_id,
        skipped=False,
        tied=False,
        eliminated=(target_id,),
        votes_count=len(valid_votes),
    )


def validate_spy_guess(
    guess: str,
    location_name: str,
) -> bool:
    """
    Проверяет догадку шпиона.

    Сравнение нечувствительно к регистру
    и лишним пробелам.
    """

    if not guess or not location_name:
        return False

    normalized_guess = " ".join(guess.casefold().split())
    normalized_location = " ".join(
        location_name.casefold().split()
    )

    return normalized_guess == normalized_location


def can_spy_guess(
    role: str,
    is_alive: bool,
    guesses_used: int,
    max_attempts: int = 2,
) -> bool:
    """Проверяет, может ли игрок использовать попытку угадывания."""

    if role != "spy":
        return False

    if not is_alive:
        return False

    if max_attempts < 1 or guesses_used < 0:
        return False

    return guesses_used < max_attempts


def get_spy_guess_result(
    guess: str,
    location_name: str,
    guesses_used: int,
    max_attempts: int = 2,
) -> dict[str, Any]:
    """
    Возвращает результат попытки шпиона.

    Сама функция не изменяет базу данных.
    """

    if max_attempts < 1:
        raise ValueError("Maximum attempts must be positive")

    if guesses_used < 0:
        raise ValueError("Invalid guesses count")

    if guesses_used >= max_attempts:
        return {
            "valid": False,
            "correct": False,
            "attempts_used": guesses_used,
            "attempts_left": 0,
            "reason": "no_attempts_left",
        }

    correct = validate_spy_guess(
        guess,
        location_name,
    )

    attempts_used = guesses_used + 1

    return {
        "valid": True,
        "correct": correct,
        "attempts_used": attempts_used,
        "attempts_left": max(0, max_attempts - attempts_used),
        "reason": "correct" if correct else "incorrect",
    }


def get_game_summary(
    players: Iterable[dict[str, Any]],
) -> dict[str, Any]:
    """Формирует сводку текущего состояния игры."""

    alive = get_alive_players(players)
    counts = get_role_counts(alive)
    result = check_winner(alive)

    return {
        "alive_players": len(alive),
        "spies_alive": counts["spies"],
        "civilians_alive": counts["civilians"],
        "winner": result.winner,
        "win_reason": result.reason,
        "is_finished": result.winner is not None,
    }
