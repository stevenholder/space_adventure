-- Sealed freight between the home worlds and the Contested Frontier
-- (docs/INTERPLANETARY.md "How it moves"). Nothing writes here until a server
-- runs with freight. A lot's row says who has it; freight_move is only added to.
CREATE TABLE freight_lot (
    id       TEXT PRIMARY KEY,
    faction  TEXT NOT NULL,
    class    TEXT NOT NULL,
    qty      BIGINT NOT NULL,
    serial   TEXT NOT NULL DEFAULT '',
    parent   TEXT NOT NULL DEFAULT '',
    depot    TEXT NOT NULL,
    place    TEXT NOT NULL,
    state    TEXT NOT NULL,
    slot     TEXT NOT NULL DEFAULT '',
    since_ms BIGINT NOT NULL,
    due_ms   BIGINT NOT NULL DEFAULT 0,
    held     TEXT NOT NULL DEFAULT '',
    rev      BIGINT NOT NULL DEFAULT 1
);
CREATE INDEX freight_lot_faction ON freight_lot (faction, state);
CREATE UNIQUE INDEX freight_lot_serial ON freight_lot (serial) WHERE serial <> '';
CREATE TABLE freight_move (
    id         TEXT PRIMARY KEY,
    lot        TEXT NOT NULL,
    faction    TEXT NOT NULL,
    rev        BIGINT NOT NULL,
    from_state TEXT NOT NULL,
    to_state   TEXT NOT NULL,
    place      TEXT NOT NULL,
    body       TEXT NOT NULL,
    at_ms      BIGINT NOT NULL
);
CREATE INDEX freight_move_lot ON freight_move (lot, rev);
CREATE INDEX freight_move_last ON freight_move (faction, from_state, at_ms);
