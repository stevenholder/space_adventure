#!/bin/bash
# run.sh <script.pt> <tag> [token-file] [xdg-dir]: one client session through the -playtest driver
# (client/godot/Game/Boot.Playtest.cs). Env: GODOT (binary), OUT (frames/logs, default /tmp/sa-play),
# PORT (server, default 18500), TMO (seconds, default 1500), SETTLE (UI shot delay).
# A bad script path hangs the client: kill its godot child by PID, never pkill -f.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
OUT=${OUT:-/tmp/sa-play}
GODOT=${GODOT:?set GODOT to the Godot mono binary}
TOK=$(cat "${3:-$OUT/char.token}")
XDG=${4:-$OUT/xdg}
mkdir -p "$XDG" "$OUT/frames/$2"
DISPLAY=${DISPLAY:-:0} XDG_DATA_HOME=$XDG timeout ${TMO:-1500} "$GODOT" --path "$REPO/client/godot" --resolution 1920x1080 -- \
  -serverUrl ws://localhost:${PORT:-18500}/ws -token "$TOK" -uiShot "$OUT/frames/$2/_ignored.png" -uiShotAfter ${SETTLE:-6} \
  -playtest "$(realpath "$1")" -playtestDir "$OUT/frames/$2" -playtestSync "$OUT/sync" > "$OUT/frames/$2.log" 2>&1
echo "exit $?"
grep -E "^pt:" "$OUT/frames/$2.log" | tail -${TAIL:-80}
