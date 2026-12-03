-- ============================================================
-- SPY BOT
-- Migration 001: Core database
-- SQLite
-- ============================================================

PRAGMA foreign_keys = ON;

-- ------------------------------------------------------------
-- USERS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    last_name TEXT,
    display_name TEXT,
    language_code TEXT NOT NULL DEFAULT 'ru',
    is_blocked INTEGER NOT NULL DEFAULT 0
        CHECK (is_blocked IN (0, 1)),
    is_banned INTEGER NOT NULL DEFAULT 0
        CHECK (is_banned IN (0, 1)),
    ban_reason TEXT,
    registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_seen_at TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (user_id > 0)
);

CREATE INDEX IF NOT EXISTS idx_users_username
ON users(username);

CREATE INDEX IF NOT EXISTS idx_users_registered
ON users(registered_at);


-- ------------------------------------------------------------
-- USER PROFILES
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS user_profiles (
    user_id INTEGER PRIMARY KEY,
    nickname TEXT,
    description TEXT,
    avatar_file_id TEXT,
    is_private INTEGER NOT NULL DEFAULT 0
        CHECK (is_private IN (0, 1)),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);


-- ------------------------------------------------------------
-- GAME CURRENCY
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS wallets (
    user_id INTEGER PRIMARY KEY,
    balance INTEGER NOT NULL DEFAULT 0
        CHECK (balance >= 0),
    total_earned INTEGER NOT NULL DEFAULT 0
        CHECK (total_earned >= 0),
    total_spent INTEGER NOT NULL DEFAULT 0
        CHECK (total_spent >= 0),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS wallet_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount INTEGER NOT NULL CHECK (amount != 0),
    balance_before INTEGER NOT NULL,
    balance_after INTEGER NOT NULL,
    transaction_type TEXT NOT NULL CHECK (
        transaction_type IN (
            'game_reward',
            'purchase',
            'refund',
            'promo',
            'achievement',
            'admin_adjustment',
            'event_reward'
        )
    ),
    description TEXT,
    reference_id TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_wallet_transactions_user
ON wallet_transactions(user_id, created_at);

CREATE TRIGGER IF NOT EXISTS wallet_transactions_no_update
BEFORE UPDATE ON wallet_transactions
BEGIN
    SELECT RAISE(ABORT, 'Wallet history is append-only');
END;

CREATE TRIGGER IF NOT EXISTS wallet_transactions_no_delete
BEFORE DELETE ON wallet_transactions
BEGIN
    SELECT RAISE(ABORT, 'Wallet history is append-only');
END;


-- ------------------------------------------------------------
-- ROOMS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_code TEXT NOT NULL UNIQUE,
    owner_id INTEGER NOT NULL,
    title TEXT,
    room_type TEXT NOT NULL DEFAULT 'public' CHECK (
        room_type IN ('public', 'private')
    ),
    status TEXT NOT NULL DEFAULT 'waiting' CHECK (
        status IN ('waiting', 'playing', 'finished', 'closed')
    ),
    max_players INTEGER NOT NULL DEFAULT 8
        CHECK (max_players BETWEEN 3 AND 20),
    min_players INTEGER NOT NULL DEFAULT 3
        CHECK (min_players BETWEEN 3 AND 20),
    game_mode TEXT NOT NULL DEFAULT 'classic',
    settings TEXT NOT NULL DEFAULT '{}',
    is_locked INTEGER NOT NULL DEFAULT 0
        CHECK (is_locked IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    started_at TEXT,
    finished_at TEXT,
    FOREIGN KEY (owner_id)
        REFERENCES users(user_id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_rooms_status
ON rooms(status);

CREATE INDEX IF NOT EXISTS idx_rooms_owner
ON rooms(owner_id);


-- ------------------------------------------------------------
-- ROOM PLAYERS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS room_players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    is_ready INTEGER NOT NULL DEFAULT 0
        CHECK (is_ready IN (0, 1)),
    is_alive INTEGER NOT NULL DEFAULT 1
        CHECK (is_alive IN (0, 1)),
    joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (room_id, user_id),
    FOREIGN KEY (room_id)
        REFERENCES rooms(id)
        ON DELETE CASCADE,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_room_players_room
ON room_players(room_id);


-- ------------------------------------------------------------
-- GAMES
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id INTEGER,
    game_mode TEXT NOT NULL DEFAULT 'classic',
    location_id TEXT,
    location_name TEXT,
    status TEXT NOT NULL DEFAULT 'created' CHECK (
        status IN (
            'created',
            'started',
            'voting',
            'finished',
            'cancelled'
        )
    ),
    phase TEXT NOT NULL DEFAULT 'waiting',
    current_round INTEGER NOT NULL DEFAULT 1,
    spy_count INTEGER NOT NULL DEFAULT 1,
    winner TEXT CHECK (
        winner IS NULL OR winner IN ('spies', 'civilians', 'draw')
    ),
    started_at TEXT,
    finished_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (room_id)
        REFERENCES rooms(id)
        ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_games_status
ON games(status);

CREATE INDEX IF NOT EXISTS idx_games_created
ON games(created_at);


-- ------------------------------------------------------------
-- GAME PLAYERS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS game_players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    nickname_snapshot TEXT,
    role TEXT NOT NULL CHECK (
        role IN ('spy', 'civilian')
    ),
    is_alive INTEGER NOT NULL DEFAULT 1
        CHECK (is_alive IN (0, 1)),
    is_winner INTEGER NOT NULL DEFAULT 0
        CHECK (is_winner IN (0, 1)),
    spy_guesses_used INTEGER NOT NULL DEFAULT 0,
    joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (game_id, user_id),
    FOREIGN KEY (game_id)
        REFERENCES games(id)
        ON DELETE CASCADE,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_game_players_game
ON game_players(game_id);

CREATE INDEX IF NOT EXISTS idx_game_players_user
ON game_players(user_id);


-- ------------------------------------------------------------
-- GAME VOTES
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS game_votes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL,
    voter_id INTEGER NOT NULL,
    target_id INTEGER,
    vote_type TEXT NOT NULL DEFAULT 'player' CHECK (
        vote_type IN ('player', 'skip')
    ),
    round_number INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (game_id, voter_id, round_number),
    FOREIGN KEY (game_id)
        REFERENCES games(id)
        ON DELETE CASCADE,
    FOREIGN KEY (voter_id)
        REFERENCES users(user_id)
        ON DELETE RESTRICT,
    FOREIGN KEY (target_id)
        REFERENCES users(user_id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_game_votes_game
ON game_votes(game_id, round_number);


-- ------------------------------------------------------------
-- GAME EVENTS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS game_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL,
    user_id INTEGER,
    event_type TEXT NOT NULL,
    event_data TEXT,
    is_private INTEGER NOT NULL DEFAULT 0
        CHECK (is_private IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (game_id)
        REFERENCES games(id)
        ON DELETE CASCADE,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_game_events_game
ON game_events(game_id, created_at);


-- ------------------------------------------------------------
-- PLAYER STATISTICS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS user_stats (
    user_id INTEGER PRIMARY KEY,
    games_played INTEGER NOT NULL DEFAULT 0,
    games_won INTEGER NOT NULL DEFAULT 0,
    spy_games INTEGER NOT NULL DEFAULT 0,
    spy_wins INTEGER NOT NULL DEFAULT 0,
    civilian_games INTEGER NOT NULL DEFAULT 0,
    civilian_wins INTEGER NOT NULL DEFAULT 0,
    total_xp INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);


-- ------------------------------------------------------------
-- ACHIEVEMENTS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS achievements (
    achievement_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    icon TEXT,
    xp_reward INTEGER NOT NULL DEFAULT 0,
    spins_reward INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK (is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS user_achievements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    achievement_id TEXT NOT NULL,
    unlocked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, achievement_id),
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE,
    FOREIGN KEY (achievement_id)
        REFERENCES achievements(achievement_id)
        ON DELETE RESTRICT
);


-- ------------------------------------------------------------
-- CARDS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS cards (
    card_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    price_spins INTEGER NOT NULL DEFAULT 0
        CHECK (price_spins >= 0),
    card_type TEXT NOT NULL,
    max_uses INTEGER NOT NULL DEFAULT 1,
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK (is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS user_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    card_id TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1
        CHECK (quantity >= 0),
    purchased_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE,
    FOREIGN KEY (card_id)
        REFERENCES cards(card_id)
        ON DELETE RESTRICT,
    UNIQUE (user_id, card_id)
);


-- ------------------------------------------------------------
-- PROMO CODES
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS promo_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code_hash TEXT NOT NULL UNIQUE,
    reward_spins INTEGER NOT NULL DEFAULT 0
        CHECK (reward_spins >= 0),
    max_activations INTEGER NOT NULL DEFAULT 1,
    activations_count INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER NOT NULL,
    expires_at TEXT,
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by)
        REFERENCES users(user_id)
        ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS promo_redemptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    promo_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    redeemed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (promo_id, user_id),
    FOREIGN KEY (promo_id)
        REFERENCES promo_codes(id)
        ON DELETE RESTRICT,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE RESTRICT
);


-- ------------------------------------------------------------
-- VERSION
-- ------------------------------------------------------------

PRAGMA user_version = 1;
