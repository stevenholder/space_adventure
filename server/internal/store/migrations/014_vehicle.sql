-- Vehicles as things in the world (docs/VEHICLES.md "The record", frozen
-- there). Nothing reads or writes this until the server's rules use it (#335);
-- the items and holds of today are turned into rows by ConvertVehicles, not here.
CREATE TABLE vehicle (
  id          TEXT PRIMARY KEY,
  def         TEXT NOT NULL,
  owner       TEXT,
  owner_name  TEXT NOT NULL DEFAULT '',
  planet      TEXT NOT NULL,
  instance    INTEGER NOT NULL DEFAULT 0,
  state       TEXT NOT NULL,
  x DOUBLE PRECISION, y DOUBLE PRECISION, z DOUBLE PRECISION,
  qx DOUBLE PRECISION, qy DOUBLE PRECISION, qz DOUBLE PRECISION, qw DOUBLE PRECISION,
  health      INTEGER NOT NULL,
  locked      INTEGER NOT NULL DEFAULT 1,
  autolock    INTEGER NOT NULL DEFAULT 1,
  stacks      TEXT NOT NULL DEFAULT '[]',
  rev         BIGINT NOT NULL DEFAULT 0,
  arrival_id  TEXT,
  made_ms     BIGINT NOT NULL,
  used_ms     BIGINT NOT NULL
);
CREATE INDEX vehicle_place ON vehicle (planet, instance);
CREATE INDEX vehicle_owner ON vehicle (owner);

-- What was done to the data once, and when.
CREATE TABLE conversion (
  name     TEXT PRIMARY KEY,
  done_ms  BIGINT NOT NULL
);
