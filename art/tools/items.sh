#!/bin/bash
# items.sh SCRIPT OUT_DIR ID...: build items of a tools/bpy script that uses parts.build(), with icon and manifest row.
#   art/tools/items.sh attachments weapons att.under.laser att.under.grip
# The icon goes to every item of server/data/items.json whose `asset` is that id: set the asset first.
# BLENDER = the command (default: blender), JOBS = how many at once (default 2),
# NOICON=1 = no icon: a model that is no item,
# ICON_VIEW = "yaw pitch" of the icon camera (default: the script's own `views`, then icon.py's), SHEET = a png to draw all the new icons on, for a look.
set -eu
art=$(cd "$(dirname "$0")/.." && pwd); script=$1 out=$art/$2; shift 2; mkdir -p "$out"
export art script out
icons() { python3 - "$art/../server/data/items.json" "$1" <<'P'
import json, sys
print(*[i["id"] for i in json.load(open(sys.argv[1]))["items"] if i.get("asset") == sys.argv[2]] or [sys.argv[2]])
P
}
one() {
  bl="${BLENDER:-blender} --factory-startup -b --python-exit-code 1 -P"; log=$(mktemp)
  f=$out/${1//./_}.glb
  $bl "$art/tools/bpy/$script.py" -- "$out" "$1" > "$log" 2>&1 \
    && { [ -n "${NOICON:-}" ] || $bl "$art/tools/bpy/icon.py" -- "$f" "$log.png" ${ICON_VIEW:-$(sed -n 's/^VIEW //p' "$log")} >> "$log" 2>&1; } \
    || { echo "$1 FAILED"; grep -vE '^(Fra|Info|Blender)' "$log" | tail -15; rm "$log"; exit 1; }
  [ -n "${NOICON:-}" ] || for i in $(icons "$1"); do cp "$log.png" "$art/icons/$i.png"; done
  python3 "$art/tools/item_rows.py" < "$log"; rm -f "$log" "$log.png"
}
export -f one icons
printf '%s\n' "$@" | xargs -P "${JOBS:-2}" -I{} bash -c 'one {}'
[ -z "${SHEET:-}" ] || {
  in=(); for i in $(for a in "$@"; do icons "$a"; done); do in+=(-i "$art/icons/$i.png"); done
  n=$((${#in[@]} / 2)); c=$(( n < 6 ? n : 6 ))
  lay=$(for ((i = 0; i < n; i++)); do printf '%s%d_%d' "$([ $i = 0 ] || echo '|')" $((i % c * 256)) $((i / c * 256)); done)
  if [ $n = 1 ]; then ffmpeg -v error -y "${in[@]}" "$SHEET"; else
  ffmpeg -v error -y "${in[@]}" -filter_complex "xstack=inputs=$n:layout=$lay:fill=0x5a6672[x];color=0x5a6672:s=$((c * 256))x$(((n + c - 1) / c * 256))[b];[b][x]overlay=shortest=1" -frames:v 1 "$SHEET"; fi; }
