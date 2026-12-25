#!/usr/bin/env bash
# Run from a clean checkout in Linux. Requires Go and Node with WebSocket support.
set -euo pipefail
cd "$(dirname "$0")/.."
unset SA_START SA_CARRY_KG SA_TIME_SCALE DATABASE_URL
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
# One binary, test-only Go overlay. Only bare hands at the pad wreck in trial mode.
node --input-type=module - "$d" <<'JS'
import fs from 'node:fs'
const dir = process.argv[2], source = process.cwd() + '/server/internal/server/cmd.go'
const original = fs.readFileSync(source, 'utf8')
const marker = 'mult := handGatherMult'
if (original.split(marker).length !== 2) throw Error('Review gather handler')
const code = original.replace('import (', 'import (\n "os"').replace(marker, marker +
  '\n if hand && nd.ID == "node.wreck" && pos[1] > 0 && pos[0]*pos[0]+pos[2]*pos[2] < 400 && os.Getenv("PAD_TRIAL") == "trial" { mult = 1 }')
fs.writeFileSync(dir+'/cmd.go',code)
fs.writeFileSync(dir+'/overlay.json',JSON.stringify({Replace:{[source]:dir+'/cmd.go'}}))
JS
(cd server && go build -overlay "$d/overlay.json" -o "$d/sa" ./cmd/server)
run_arm() (
  local port=$1 arm=$2
  SA_WORLD="$PWD/test/world" SA_GUESTS=1 PAD_TRIAL="$arm" "$d/sa" -listen "127.0.0.1:$port" -metrics '' >"$d/$arm.log" 2>&1 &
  pid=$!
  trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
  sleep 2
  kill -0 "$pid" || { tail "$d/$arm.log"; exit 1; }
  timeout 300 node test/salvage-ab.mjs "$port" "$arm"
)
run_arm 18711 control & a=$!
run_arm 18712 trial & b=$!
result=0
wait "$a" || result=1
wait "$b" || result=1
exit "$result"
