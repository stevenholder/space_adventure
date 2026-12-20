-- Phase 33: production machines (docs/GDD.md "Machines"). A machine is a
-- structure row whose `machine` column holds its buffers, job queue,
-- running unit and links as the server's JSON (the same shape-in-a-column
-- approach as `stacks`); '' for every other structure. One statement both
-- engines take as written, so no .postgres.sql override.
ALTER TABLE structure ADD COLUMN machine TEXT NOT NULL DEFAULT '';
