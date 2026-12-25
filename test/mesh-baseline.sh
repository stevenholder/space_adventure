#!/usr/bin/env bash
# The single-host load baseline (#254, docs/SERVER-MESH.md). Every row runs on
# a fresh server and a fresh database in a throwaway Postgres, on ports of its
# own: never kind's 18080, never a database that holds anything.
#
#   test/mesh-baseline.sh                       the whole matrix, ~11 min
#   CLIENTS="2 32" MIXES=crowd DUR=10s test/mesh-baseline.sh
#   RELAY=1 ...                                 through the plain relay
#
# The server and the bots get separate CPUs, so the bots cannot slow the
# server; SERVER_CPUS and BOT_CPUS move them. One JSON line per row, to OUT.
set -euo pipefail
cd "$(dirname "$0")/.."

CLIENTS=${CLIENTS:-"2 16 32 64 128"}
MIXES=${MIXES:-"crowd spread fight storm"}
DUR=${DUR:-20s}
SEED=${SEED:-1}
RELAY=${RELAY:-}
SERVER_CPUS=${SERVER_CPUS:-0-1}
BOT_CPUS=${BOT_CPUS:-4-7}
RELAY_CPUS=${RELAY_CPUS:-2-3}
OUT=${OUT:-/tmp/mesh-baseline.jsonl}
PORT=${PORT:-18400}
PG=sa-mesh-pg-$$
PG_PORT=${PG_PORT:-55441}

tmp=$(mktemp -d)
server='' relay=''
stop() { # real pids only
	for p in $relay $server; do kill "$p" 2>/dev/null || true; wait "$p" 2>/dev/null || true; done
	relay='' server=''
}
trap 'stop; docker rm -f "$PG" >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT

(cd server && go build -ldflags "-X main.buildID=$(git rev-parse --short HEAD:server)" -o "$tmp/server" ./cmd/server && go build -o "$tmp/meshload" ./cmd/meshload)
docker run -d --rm --name "$PG" -e POSTGRES_PASSWORD=test -e POSTGRES_USER=test -e POSTGRES_DB=test \
	-p "127.0.0.1:$PG_PORT:5432" postgres:17-alpine >/dev/null
for _ in $(seq 60); do docker exec "$PG" psql -h 127.0.0.1 -U test -c 'select 1' >/dev/null 2>&1 && break; sleep .5; done

: >"$OUT"
row=0 failed=0
for mix in $MIXES; do
	for n in $CLIENTS; do
		row=$((row + 1))
		docker exec "$PG" createdb -U test "row$row"
		start=''
		[ "$mix" = fight ] && start='weapon.pulse=1,ammo.cell=300'
		SA_WORLD="$PWD/test/world" SA_GUESTS=1 SA_CARRY_KG=10000 SA_START=$start \
			DATABASE_URL="postgres://test:test@127.0.0.1:$PG_PORT/row$row?sslmode=disable" \
			taskset -c "$SERVER_CPUS" "$tmp/server" -listen "127.0.0.1:$PORT" -metrics "127.0.0.1:$((PORT + 1))" >"$tmp/server.log" 2>&1 &
		server=$!
		for _ in $(seq 100); do curl -fsS "http://127.0.0.1:$PORT/healthz" >/dev/null 2>&1 && break; sleep .1; done
		kill -0 "$server" || { cat "$tmp/server.log" >&2; exit 1; }
		url=ws://127.0.0.1:$PORT/ws
		if [ -n "$RELAY" ]; then
			taskset -c "$RELAY_CPUS" "$tmp/meshload" relay -listen "127.0.0.1:$((PORT + 2))" -to "$url" &
			relay=$!
			url=ws://127.0.0.1:$((PORT + 2))/ws
			sleep .5
		fi
		taskset -c "$BOT_CPUS" "$tmp/meshload" -url "$url" -metrics "http://127.0.0.1:$((PORT + 1))/metrics" \
			-n "$n" -mix "$mix" -dur "$DUR" -seed "$SEED" -label "${RELAY:+relay}" 2>"$tmp/bots.log" | tee -a "$OUT" ||
			{ failed=1; echo "FAILED: $mix with $n clients" >&2; tail -3 "$tmp/bots.log" >&2; }
		stop
	done
done
exit $failed
