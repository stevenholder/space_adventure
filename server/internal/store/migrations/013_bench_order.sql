-- Owner-private basic bench output and deadline, committed with the bag.
ALTER TABLE player ADD COLUMN bench_order TEXT NOT NULL DEFAULT 'null';
