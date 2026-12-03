-- Track actual lobby activity for the 15-minute idle-room timeout.
ALTER TABLE rooms ADD COLUMN last_activity_at TEXT;

UPDATE rooms
SET last_activity_at = created_at
WHERE last_activity_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_rooms_waiting_activity
ON rooms(status, last_activity_at);

PRAGMA user_version = 6;
