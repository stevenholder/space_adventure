-- Where a vehicle that is out of the world is stored (docs/HANGARS.md "The
-- record"): a port's id; NULL is the main port of its place. It means nothing
-- in another state than 'towed'.
ALTER TABLE vehicle ADD COLUMN port TEXT;
