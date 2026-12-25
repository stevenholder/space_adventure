#!/bin/bash
# undersuits.sh [KEY...]: the worn undersuit for both player bodies, then each pattern's item, icon and manifest row.
# BLENDER = the command (default: blender), JOBS = how many at once (default 2). Keys: SUITS in tools/bpy/undersuits.py.
set -eu
art=$(cd "$(dirname "$0")/.." && pwd); tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; export art tmp
bl() { ${BLENDER:-blender} --factory-startup -b --python-exit-code 1 -P "$@" > "$tmp/$$.log" 2>&1 || { grep -vE '^(Fra|Info|Blender)' "$tmp/$$.log" | tail -20; exit 1; }; }
body() { bl "$art/tools/bpy/undersuit_body.py" -- "$1" "$art/chars/$2.glb" "$art/armor/undersuit.$1.glb"; python3 "$art/tools/item_rows.py" < "$tmp/$$.log"; }
one() {
  bl "$art/tools/bpy/undersuits.py" -- "$1" "$art/items/undersuit_${1//./_}.glb" "$tmp/$1.glb" "$art/armor/undersuit.char.player.glb"
  python3 "$art/tools/item_rows.py" < "$tmp/$$.log"
  case $1 in camo.compact|camo.assembly) light=1.3 ;; *) light=0 ;; esac      # too dark for the bag as they are
  bl "$art/tools/bpy/icon.py" -- "$tmp/$1.glb" "$art/icons/undersuit.$1.png" 62 6 $light
}
export -f bl body one
printf '%s\n' "char.player player" "char.player.f player_f" | xargs -P "${JOBS:-2}" -L1 bash -c 'body "$0" "$1"'
[ $# -gt 0 ] || set -- $(sed -n '/^SUITS/,/^}/s/^    "\([^"]*\)".*/\1/p' "$art/tools/bpy/undersuits.py")
printf '%s\n' "$@" | xargs -P "${JOBS:-2}" -I{} bash -c 'one {}'
