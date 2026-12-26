-- See 023_station_over_haven.sql: only the JSON differs.
UPDATE player SET planet = 'haven', pos_y = pos_y - 2850,
  safe_place = jsonb_set(jsonb_set(safe_place::jsonb, '{place}', '"haven"'), '{pos,1}', to_jsonb((safe_place::jsonb #>> '{pos,1}')::float8 - 2850))::text
WHERE planet = 'space' AND pos_y BETWEEN 5340 AND 5365 AND pos_x BETWEEN -30 AND 30 AND pos_z BETWEEN -25 AND 25;
UPDATE vehicle SET planet = 'haven', y = y - 2850, rev = rev + 1
WHERE planet = 'space' AND state <> 'towed' AND arrival_id IS NULL AND y BETWEEN 5340 AND 5365 AND x BETWEEN -30 AND 30 AND z BETWEEN -25 AND 25;
UPDATE vehicle SET planet = 'haven', port = 'space.haven-station', rev = rev + 1
WHERE planet = 'space' AND state = 'towed' AND arrival_id IS NULL;
