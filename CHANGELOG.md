# Changelog

All notable project changes are documented here.

## Unreleased — Sale-readiness audit

- Serialized player-triggered and timer-triggered vote resolution through one per-game lock.
- Made persistent game timer execution retry on failures and delete only the exact timer instance that fired.
- Added recovery paths for phase transitions where the next phase timer was not persisted.
- Added automated unit and database/gameplay tests for voting, win conditions, spy guesses, user lifecycle, blocked users, and 3/5/10-player games.
- Added a documented proprietary rights notice pending final chain-of-title and third-party asset review.

## 2026-12-04 — Branded photo pack

- Added 16:9 noir photo assets for game categories and locations.
- Added image attribution manifest.
- Connected image panels to the game flow.
