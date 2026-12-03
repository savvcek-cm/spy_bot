-- Preserve Telegram forum topic routing for each room.
ALTER TABLE rooms ADD COLUMN topic_id INTEGER;
