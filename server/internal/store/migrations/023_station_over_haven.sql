-- Haven Station moved from open space into Haven's place and 2,850 m down
-- (docs/SOLAR-SYSTEM.md "Haven Station comes along"): who and what is on its deck
-- goes along, and so does what was stored at it.
UPDATE player SET planet = 'haven', pos_y = pos_y - 2850,
  safe_place = json_set(safe_place, '$.place', 'haven', '$.pos[1]', json_extract(safe_place, '$.pos[1]') - 2850)
WHERE planet = 'space' AND pos_y BETWEEN 5340 AND 5365 AND pos_x BETWEEN -30 AND 30 AND pos_z BETWEEN -25 AND 25;
UPDATE vehicle SET planet = 'haven', y = y - 2850, rev = rev + 1
WHERE planet = 'space' AND state <> 'towed' AND arrival_id IS NULL AND y BETWEEN 5340 AND 5365 AND x BETWEEN -30 AND 30 AND z BETWEEN -25 AND 25;
UPDATE vehicle SET planet = 'haven', port = 'space.haven-station', rev = rev + 1
WHERE planet = 'space' AND state = 'towed' AND arrival_id IS NULL;
