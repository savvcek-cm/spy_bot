-- Persistent game timers and room chat routing.
ALTER TABLE rooms ADD COLUMN chat_id INTEGER;

CREATE TABLE IF NOT EXISTS game_timers (
    game_id INTEGER PRIMARY KEY,
    timer_type TEXT NOT NULL CHECK (timer_type IN ('discussion', 'voting', 'guessing')),
    deadline_at TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_game_timers_deadline
ON game_timers(deadline_at);
