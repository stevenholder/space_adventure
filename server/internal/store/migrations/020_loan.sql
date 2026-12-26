-- A vehicle drawn at a place of the Contested Frontier (docs/FRONTIER-WAR.md) is
-- lent: it is gone when it has stood empty for a while.
ALTER TABLE vehicle ADD COLUMN loan INTEGER NOT NULL DEFAULT 0;
