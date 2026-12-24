#!/usr/bin/env bash
# Runs one Go package's tests as N processes at once, each with its own slice
# of the test list. For internal/server: its tests mostly wait on the 20 Hz
# tick, and they share package globals, so processes, not t.Parallel().
#
#   cd server && ../tools/test-shards.sh ./internal/server [N, default 8]
#
# Prints the full log of a shard that fails. Exits 1 if any did.
set -euo pipefail
pkg=$1 n=${2:-8}
dir=$(go list -f '{{.Dir}}' "$pkg")
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

go test -c -o "$tmp/t" "$pkg"
cd "$dir" # where `go test` runs a package's tests
"$tmp/t" -test.list . | grep -v '^Benchmark' >"$tmp/list"

pids=()
for ((i = 0; i < n; i++)); do
  names=$(awk -v n="$n" -v i="$i" 'NR % n == i' "$tmp/list" | paste -sd'|')
  [ -n "$names" ] || continue # an empty -test.run would run everything
  "$tmp/t" -test.timeout=10m -test.v -test.run "^($names)\$" >"$tmp/$i.log" 2>&1 &
  pids[i]=$!
done

failed=0
for i in "${!pids[@]}"; do
  wait "${pids[i]}" && continue
  failed=1
  echo "=== shard $i/$n FAILED"
  cat "$tmp/$i.log"
done

# Every listed test started, once: a slicing mistake must not pass quietly.
ran=$(cat "$tmp"/*.log | grep -cE '^=== RUN +[^/]+$' || true)
listed=$(wc -l <"$tmp/list")
if [ "$failed" = 0 ] && [ "$ran" != "$listed" ]; then
  echo "ran $ran of $listed tests" >&2
  failed=1
fi
echo "$pkg: $ran of $listed tests in $n shards, $SECONDS s; failed=$failed"
grep -hE '^--- FAIL' "$tmp"/*.log || true
exit "$failed"
