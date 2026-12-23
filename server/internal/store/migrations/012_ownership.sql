-- Durable ownership (docs/SERVER-MESH.md "Durable records", frozen there).
-- Nothing reads these columns and tables until a server runs with SA_MESH=1;
-- a build from before this migration still reads and writes the database.
--
-- character_id: public name of a character, never a credential (the token
-- is). New code makes it in Go; the default fills the existing rows and those
-- an older build inserts.
--
-- SQLite cannot add a NOT NULL column with a random default, so the table is
-- rebuilt; Postgres adds columns (012_ownership.postgres.sql).
CREATE TABLE player_new (
  token         TEXT PRIMARY KEY,
  name          TEXT NOT NULL,
  credits       BIGINT NOT NULL,
  inventory     TEXT NOT NULL,
  equipped      TEXT NOT NULL,
  pos_x         REAL NOT NULL,
  pos_y         REAL NOT NULL,
  pos_z         REAL NOT NULL,
  created_ms    BIGINT NOT NULL,
  updated_ms    BIGINT NOT NULL,
  account_id    TEXT,
  missions      TEXT NOT NULL DEFAULT '{}',
  skills        TEXT NOT NULL DEFAULT '{}',
  body          TEXT NOT NULL DEFAULT 'char.player',
  hair          TEXT NOT NULL DEFAULT 'hair.none',
  skin          TEXT NOT NULL DEFAULT 'skin.01',
  suit          TEXT NOT NULL DEFAULT 'suit.slate',
  planet        TEXT NOT NULL DEFAULT 'home',
  character_id  TEXT NOT NULL DEFAULT (lower(hex(randomblob(16)))),
  instance      INTEGER NOT NULL DEFAULT 0,
  owner_host    TEXT,
  owner_epoch   BIGINT NOT NULL DEFAULT 0,
  save_rev      BIGINT NOT NULL DEFAULT 0,
  safe_place    TEXT,
  arrival_id    TEXT
);
INSERT INTO player_new (token, name, credits, inventory, equipped, pos_x, pos_y, pos_z, created_ms, updated_ms,
  account_id, missions, skills, body, hair, skin, suit, planet)
SELECT token, name, credits, inventory, equipped, pos_x, pos_y, pos_z, created_ms, updated_ms,
  account_id, missions, skills, body, hair, skin, suit, planet
FROM player;
DROP TABLE player;
ALTER TABLE player_new RENAME TO player;
CREATE UNIQUE INDEX player_character_name ON player (lower(name)) WHERE account_id IS NOT NULL;
CREATE UNIQUE INDEX player_character_id ON player (character_id);

ALTER TABLE structure ADD COLUMN instance INTEGER NOT NULL DEFAULT 0;
CREATE INDEX structure_place ON structure (planet, instance);

-- One row per process start. Times are Unix millis by the database's clock.
CREATE TABLE mesh_host (
  host_uid        TEXT    PRIMARY KEY,
  addr            TEXT    NOT NULL,
  build           TEXT    NOT NULL,
  contract        INTEGER NOT NULL,
  data_hash       TEXT    NOT NULL,
  state           TEXT    NOT NULL,
  capacity        INTEGER NOT NULL,
  lease_until_ms  BIGINT  NOT NULL
);

-- Who simulates a place; host_uid NULL is nobody.
CREATE TABLE mesh_place (
  place     TEXT    NOT NULL,
  instance  INTEGER NOT NULL,
  host_uid  TEXT,
  epoch     BIGINT  NOT NULL,
  PRIMARY KEY (place, instance)
);

-- One crossing: reserved, then committed or aborted.
CREATE TABLE mesh_transfer (
  id                TEXT    PRIMARY KEY,
  state             TEXT    NOT NULL,
  src_host          TEXT    NOT NULL,
  src_place         TEXT    NOT NULL,
  src_instance      INTEGER NOT NULL,
  src_epoch         BIGINT  NOT NULL,
  dst_host          TEXT    NOT NULL,
  dst_place         TEXT    NOT NULL,
  dst_instance      INTEGER NOT NULL,
  dst_epoch         BIGINT  NOT NULL,
  members           TEXT    NOT NULL,
  snapshot          TEXT,
  snapshot_version  INTEGER,
  src_tick          BIGINT,
  expires_ms        BIGINT  NOT NULL,
  committed_ms      BIGINT
);

CREATE TABLE mesh_party (
  party_id      TEXT    NOT NULL,
  character_id  TEXT    NOT NULL UNIQUE,
  joined_ms     BIGINT  NOT NULL,
  PRIMARY KEY (party_id, character_id)
);

-- What a host owes a character it does not own; the owner collects it. A
-- collected grant stays for a while, so that one sent twice is paid once.
CREATE TABLE mesh_inbox (
  id            TEXT  PRIMARY KEY,
  character_id  TEXT  NOT NULL,
  grant_json    TEXT  NOT NULL,
  collected_ms  BIGINT
);
CREATE INDEX mesh_inbox_character ON mesh_inbox (character_id);
