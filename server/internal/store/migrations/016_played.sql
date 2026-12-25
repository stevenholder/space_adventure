-- When a host last saved the character while playing it. The login line lets
-- those who were just here go first (docs/PLAYER-LIMITS.md "Logging in").
ALTER TABLE player ADD COLUMN played_ms BIGINT NOT NULL DEFAULT 0;
