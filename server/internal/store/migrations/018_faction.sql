-- Whom a character fights for (docs/GDD.md "Factions and standing"): '' for
-- nobody; when it left its last faction, unix seconds, 0 for never; and how it
-- stands with each, with what today has given already, as JSON.
ALTER TABLE player ADD COLUMN faction TEXT NOT NULL DEFAULT '';
ALTER TABLE player ADD COLUMN faction_left BIGINT NOT NULL DEFAULT 0;
ALTER TABLE player ADD COLUMN standing TEXT NOT NULL DEFAULT '{}';
