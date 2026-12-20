-- Phase 29 (see 009_item_instances.sql): the planet id, and the item uid
-- sequence. One nextval reserves a block of UIDBlock (1000) uids, so the
-- sequence steps by the block; every value it ever returns is the start
-- of a block nobody else holds.
ALTER TABLE player ADD COLUMN planet TEXT NOT NULL DEFAULT 'home';
ALTER TABLE structure ADD COLUMN planet TEXT NOT NULL DEFAULT 'home';
CREATE SEQUENCE IF NOT EXISTS item_uid_seq START WITH 1 INCREMENT BY 1000;
