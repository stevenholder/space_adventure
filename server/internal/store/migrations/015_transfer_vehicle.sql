-- The vehicle a crossing is for (docs/VEHICLES.md "On the mesh"); NULL for a
-- loaner, which has no row.
ALTER TABLE mesh_transfer ADD COLUMN vehicle_id TEXT;
