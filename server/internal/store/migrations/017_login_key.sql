-- What opens a character once its account changed the password. NULL: its token
-- does, as before. The token itself stays: structures, trainings and machines
-- name their owner by it (docs/GDD.md "The door").
ALTER TABLE player ADD COLUMN login_key TEXT;
CREATE UNIQUE INDEX player_login_key ON player (login_key);
