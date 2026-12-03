# Sale-readiness audit report

**Audit date:** 2026-12-04  
**Audited repository:** `savvcek-cm/spy_bot`  
**Production branch at audit start:** `main`  
**Audit branch:** `audit/sale-readiness-2026-12-04`  
**Pull request:** https://github.com/savvcek-cm/spy_bot/pull/5

## Executive summary

The repository has a working application structure and a production Railway deployment. The audit found reliability and operational risks that needed correction before a commercial handover. Fixes and regression tests are isolated in the audit branch; they have not been merged into production.

## Changes in the audit branch

- Vote submission and timer-triggered vote resolution now share one per-game lock.
- Persistent game timers are retained until their exact transition succeeds. A replacement timer cannot be deleted by the task that fired the previous deadline.
- Timer transitions retry transient failures and recover the next phase deadline after partially completed transitions.
- SQLite connections are isolated by asyncio task. Concurrent Telegram updates no longer share one connection and accidentally commit another update's transaction.
- Remaining database connections are closed during graceful shutdown; active game timer tasks are cancelled cleanly while their durable deadlines remain persisted.
- If any player cannot receive their private role, the game is cancelled and the lobby is reopened instead of leaving a partially started game.
- Unfinished settings and VIP controls were removed from the live menus. Unused keyboard exports with callbacks that have no active handlers were removed from the public keyboard API.
- Added automated tests for game logic, voting, winner conditions, spy guesses, 3/5/10-player game creation, user lifecycle, blocked users, task-local database connections, and timer restoration.
- Added this report, runtime architecture documentation, a changelog, README test instructions, and a proprietary rights notice.

## Verification evidence

The GitHub Actions workflow runs the following checks:

1. Compile every Python file.
2. Validate JSON game data.
3. Apply all SQL migrations to a clean SQLite database.
4. Import every application module and validate public keyboard exports.
5. Run startup initialization against a temporary SQLite database.
6. Run the unit and gameplay regression suite.

The audit branch has successful CI runs for the database isolation and timer-restoration changes. The final head must also have a successful CI run before merge.

## Production deployment observed during audit

Railway production service `spy_bot` was observed as:

- Deployment status: `SUCCESS`
- Replica status: `1/1 Online`
- Active critical notifications: `0`
- Active warnings: `0`
- Configured start command: `python main.py`
- Configured source: `savvcek-cm/spy_bot`, branch `main`
- Attached persistent volumes: **none**

The production service still runs the old `main` commit. The audit branch has not been deployed.

## Remaining blockers before a commercial handover

### Critical infrastructure

- Attach a persistent Railway volume and point `DATABASE_PATH` at its mount. The current service has no attached volume, so SQLite data is not protected against container replacement or redeploy.
- Run a controlled staging deployment with the new task-local connection model before promoting it to production.
- Verify a full backup and restore on a separate database copy.
- Confirm that Railway restart policy and recovery behavior meet the required service-level expectations.

### End-to-end and business validation

- Exercise the complete Telegram flow with real test accounts: create room, join, ready, start, distribute roles, discuss, vote, eliminate, finish, and restart.
- Test blocked/deleted accounts and Telegram API failures during every message-delivery stage.
- Test payment submission, evidence review, approval, rejection, idempotency, and wallet ledger reconciliation with non-production payments.
- Verify every administrative permission boundary with separate owner, admin, support, and payment-staff accounts.
- Add external uptime/error monitoring and an operational alert channel.

### Legal and sale package

- Confirm chain of title for all source code and contributor work.
- Review every third-party package and image license. The photo attribution manifest is in `assets/images/photo-pack/ATTRIBUTION.json`.
- Complete the commercial transfer agreement and define whether the sale includes source code, deployment infrastructure, bot token, user database, domains, and support.
- Replace this repository notice with the final license/assignment terms approved by the rights holder.

## Deployment constraints

The bot uses Telegram long polling and is designed for one active replica. Per-game locks are process-local. Do not scale this service to multiple active replicas until distributed coordination and polling ownership are implemented.

## Acceptance status

This report records an engineering audit and a verified CI baseline. It does **not** certify that the software is bug-free, independently security-audited, legally cleared, or worth a particular sale price. A $3,000 sale price depends on buyer demand, traction, revenue, rights, operational handover, and demonstrated reliability in addition to code quality.
