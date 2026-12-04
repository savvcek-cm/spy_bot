# Runtime architecture

## Startup

`main.py` validates required environment variables, authenticates the configured
Telegram bot with `get_me`, registers all aiogram routers, initializes SQLite
migrations and application catalogs, restores persistent game timers, starts
idle-room cleanup, and begins long polling.

## Application layers

- `handlers/`: Telegram commands, callback queries, and FSM conversations.
- `keyboards/`: Inline keyboard construction and callback payloads.
- `services/`: Game orchestration, business rules, timers, payments, support,
  permissions helpers, UI composition, and notifications.
- `database/`: SQLite connection lifecycle, ordered SQL migrations, and
  repository-style operations for users, rooms, games, permissions, and
  achievements.
- `data/`: JSON catalogs for locations, categories, questions, and achievements.
- `assets/images/`: Branded game imagery.

## Game lifecycle

1. A player creates a room; the creator is inserted as its first ready participant.
2. Players join through the room code or public-room listing.
3. The host starts the game after minimum-player and readiness checks.
4. `GameManager` assigns roles, persists the game, and transitions it to the
   question/discussion phase.
5. The timer transitions the game to voting. Votes are persisted in SQLite.
6. Vote resolution eliminates a player, checks win conditions, and advances the
   round or finishes the game.
7. Timer deadlines are stored in `game_timers` and restored at startup.

## Persistence and concurrency

SQLite is configured with foreign keys, WAL journaling, and a busy timeout.
Schema changes are applied in numeric order and recorded in
`schema_migrations`. Runtime connections are task-local: concurrent Telegram
updates do not share one SQLite connection or accidentally commit each other's
multi-statement transactions. Completed task connections are closed lazily on
the next database access and all remaining connections are closed on shutdown.
Per-game asyncio locks serialize vote submission and resolution within one
running bot process. The current design assumes a single
active bot process; horizontal multi-replica operation requires a distributed
lock or database-level atomic state machine.

## Deployment

The current runtime uses aiogram long polling and is intended to run as one
active replica. Do not run multiple production replicas with the same bot token:
Telegram polling conflicts and in-memory locks are process-local. Use a
persistent Railway volume for the SQLite database and backups. Never commit
`.env`, tokens, production databases, or backups.

## Operational gaps to close before a commercial handover

- Run integration tests against the actual deployment environment.
- Verify backup and restore on a separate database copy.
- Confirm all Telegram callbacks and menu paths end-to-end.
- Review payment/refund workflows with a non-production account.
- Add external monitoring and alerting.
- Verify copyright ownership and all third-party image/library terms.
