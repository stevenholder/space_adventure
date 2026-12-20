-- Phase 29: item instances and the planet id (docs/GDD.md "Item
-- instances"). Inventory, equipped and chest JSON gain instance fields in
-- place (the columns stay TEXT; rows migrate lazily on load). item_uid is
-- SQLite's stand-in for a sequence: one row, `next` the first uid not yet
-- handed out; the server reserves blocks from it (store.ReserveUIDs).
-- Postgres uses a real sequence instead (009_item_instances.postgres.sql).
ALTER TABLE player ADD COLUMN planet TEXT NOT NULL DEFAULT 'home';
ALTER TABLE structure ADD COLUMN planet TEXT NOT NULL DEFAULT 'home';
CREATE TABLE IF NOT EXISTS item_uid (
  id   INTEGER PRIMARY KEY CHECK (id = 1),
  next BIGINT  NOT NULL
);
INSERT INTO item_uid (id, next) VALUES (1, 1);
