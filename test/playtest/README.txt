A real client, driven by -playtest scripts.

  server:  SA_WORLD=../test/world (every kind of node by the pad), accounts only, port 18500-18599
  char:    ./mkchar.sh nova@example.com Nova > $OUT/char.token
  run:     GODOT=... OUT=/tmp/sa-play ./run.sh gather-hands.pt hands
  pair:    revive_b.pt (second account, token + xdg args) and revive_a.pt at the same time; they meet via signal/await
  sheets:  $GODOT --headless --script sheet.gd -- out.png <cols> frame1.png frame2.png ...

The stage scripts of the new-player path walked the old 150 m planet and went with it (#357).
Their results are in docs/QA-STATUS.md, "Stage 3 playthrough (2026-12-20)".
