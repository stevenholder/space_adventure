package store

// ResetPostgres empties the throwaway test database (`make test-pg`) by
// dropping the whole schema. The tests used to drop a hand-kept list of
// tables, and every migration that added a table (011: training) broke the
// next test's Migrate with "relation already exists".
func ResetPostgres(s *Store) {
	s.DB.Exec(`DROP SCHEMA public CASCADE`)
	s.DB.Exec(`CREATE SCHEMA public`)
}
