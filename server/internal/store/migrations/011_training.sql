CREATE TABLE training (
  token TEXT PRIMARY KEY,
  revision BIGINT NOT NULL,
  checkpoint TEXT NOT NULL
);
