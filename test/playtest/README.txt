Stage-by-stage new-player playthrough (docs/QA-STATUS.md "Stage 3 playthrough (2026-12-20)").
A real client, driven by -playtest scripts; the character earns everything by play.

  server:  SA_WORLD=home (the scripts walk the old planet), SA_TIME_SCALE=0.1 (stages 1-3d) or unset (3e on), accounts only, port 18500-18599
  char:    ./mkchar.sh nova@example.com Nova > $OUT/char.token
  run:     GODOT=... OUT=/tmp/sa-play ./run.sh stage1.pt s1        (then stage2a, stage2b_bag, ...)
  pair:    revive_b.pt (second account, token + xdg args) and revive_a.pt at the same time; they meet via signal/await
  sheets:  $GODOT --headless --script sheet.gd -- out.png <cols> frame1.png frame2.png ...

The scripts are the run as played, in order; each starts where the last one left the character.
stage3e_haul.pt's machine-link steps failed (second chest 6.3 m from the smelter); stage3f fixes that by moving the chest.
