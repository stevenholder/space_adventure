#!/bin/bash
# mkchar.sh <email> <name> -> prints the character token
B=http://localhost:${PORT:-18500}
H=(-H 'Content-Type: application/json' -H 'X-Requested-With: playtest')
curl -s "${H[@]}" -X POST $B/api/register -d "{\"email\":\"$1\",\"password\":\"orbital-insertion\"}" >/dev/null
S=$(curl -s "${H[@]}" -X POST $B/api/game-login -d "{\"email\":\"$1\",\"password\":\"orbital-insertion\"}" | python3 -c 'import json,sys;print(json.load(sys.stdin)["session"])')
curl -s "${H[@]}" -H "Authorization: Bearer $S" -X POST $B/api/characters -d "{\"name\":\"$2\",\"body\":\"char.player.f\"}" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d.get("token") or d)'
