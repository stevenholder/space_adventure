-- Durable ownership (docs/SERVER-MESH.md "Durable records", frozen there).
-- Nothing reads these columns and tables until a server runs with SA_MESH=1;
-- a build from before this migration still reads and writes the database.
--
-- character_id: public name of a character, never a credential (the token
-- is). New code makes it in Go; the default fills the existing rows and those
-- an older build inserts.
ALTER TABLE player ADD COLUMN character_id TEXT NOT NULL DEFAULT gen_random_uuid()::text;
CREATE UNIQUE INDEX player_character_id ON player (character_id);
ALTER TABLE player ADD COLUMN instance INTEGER NOT NULL DEFAULT 0;
ALTER TABLE player ADD COLUMN owner_host TEXT;
ALTER TABLE player ADD COLUMN owner_epoch BIGINT NOT NULL DEFAULT 0;
ALTER TABLE player ADD COLUMN save_rev BIGINT NOT NULL DEFAULT 0;
ALTER TABLE player ADD COLUMN safe_place TEXT;
ALTER TABLE player ADD COLUMN arrival_id TEXT;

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
