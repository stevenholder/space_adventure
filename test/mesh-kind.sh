#!/usr/bin/env bash
# The two sector hosts on kind (`make mesh-check`, after `make mesh-up`):
# registration, readiness, drain (F19, as far as there are crossings), two
# hosts for one place (F21), a killed host, and the site through the gateways.
# docs/SERVER-MESH.md, M2 and M3.
#
# It restarts hosts and leaves the stack as it found it: one pod per place.
set -uo pipefail
NS=space-adventure-mesh
k() { kubectl --context "${KUBE_CONTEXT:-kind-space-adventure}" -n "$NS" "$@"; }
sql() { k exec deploy/postgres -- psql -U space -d space -Atc "$1"; }
now() { date +%s%3N; }
fails=0
check() { # name, then the command that must succeed
  local name=$1; shift
  if "$@"; then echo "PASS $name"; else echo "FAIL $name"; fails=$((fails + 1)); fi
}
until_ok() { # seconds, then the command
  local end=$(($(now) + $1 * 1000)); shift
  until "$@"; do [ "$(now)" -lt "$end" ] || return 1; sleep 0.3; done
}

holder() { sql "SELECT host_uid FROM mesh_place JOIN mesh_host USING (host_uid) WHERE place = '$1' AND state = 'ready'
  AND lease_until_ms > extract(epoch FROM clock_timestamp()) * 1000"; }
state() { sql "SELECT state FROM mesh_host WHERE host_uid = '$1'"; }
pods() { k get pods -l "space-adventure/place=$1" --no-headers "${@:2}" 2>/dev/null; }
is() { [ -n "$1" ] && [ "$("${@:2}")" = "$1" ]; }
held_by_other() { local h; h=$(holder "$1"); [ -n "$h" ] && [ "$h" != "$2" ]; }
endpoints() { k get endpoints "sector-$1" -o jsonpath='{range .subsets[*].addresses[*]}{.ip}{"\n"}{end}' 2>/dev/null | grep -c .; }
restarts() { k get pods -l "space-adventure/place=$1" -o jsonpath='{range .items[*]}{.status.containerStatuses[0].restartCount}{"\n"}{end}' | paste -sd+ | bc; }
one_pod() { [ "$(pods "$1" | wc -l)" = 1 ] && k rollout status "deploy/sector-$1" --timeout=1s >/dev/null 2>&1; }

# The site, through the gateway Service: its answer comes from Haven's host.
page() { k get --raw "/api/v1/namespaces/$NS/services/gateway:8080/proxy/" 2>/dev/null | grep -qi '<html'; }
gateways() { k get deploy/gateway -o jsonpath='{.status.readyReplicas}'; }

finish() { k scale deploy/sector-haven --replicas=1 >/dev/null; }
trap finish EXIT

# ---- registration ---------------------------------------------------------
check "both places have a ready host" until_ok 30 eval '[ -n "$(holder haven)" ] && [ -n "$(holder space)" ]'
[ "$fails" = 0 ] || { echo "OVERALL: FAIL (not up: make mesh-status)"; exit 1; }
check "two different hosts, one address each" is 2 sql "SELECT count(DISTINCT addr) FROM mesh_place JOIN mesh_host USING (host_uid)"
check "same game data on both" is 1 sql "SELECT count(DISTINCT data_hash) FROM mesh_place JOIN mesh_host USING (host_uid)"
space=$(holder space)
check "two gateways ready" until_ok 30 is 2 gateways
check "the site answers through a gateway" until_ok 10 page

# ---- F21: a second host for one place -------------------------------------
haven=$(holder haven)
k scale deploy/sector-haven --replicas=2 >/dev/null
second() { [ "$(sql "SELECT count(*) FROM mesh_host WHERE state = 'starting' AND lease_until_ms > extract(epoch FROM clock_timestamp()) * 1000")" = 1 ]; }
check "F21 a second host registers and waits" until_ok 30 second
sleep 25 # past its lease, its liveness probe and the first host's lease
check "F21 it is alive, and still waits after 25 s" second
check "F21 it was not restarted" is 0 restarts haven
check "F21 only the first takes connections" is 1 endpoints haven
check "F21 the first still holds the place" is "$haven" holder haven

# ---- a killed host: the one that waits takes over -------------------------
# kill -9 from the node: deleting a pod, even by force, asks politely first.
cid=$(k get pods -l space-adventure/place=haven -o jsonpath='{range .items[*]}{.status.containerStatuses[0].ready} {.status.containerStatuses[0].containerID}{"\n"}{end}' | sed -n 's|^true containerd://||p')
node() { docker exec "${KIND_NODE:-space-adventure-control-plane}" "$@"; }
pid=$(node crictl inspect -o go-template --template '{{.info.pid}}' "$cid")
t=$(now)
check "one ready host to kill" [ "${pid:-0}" -gt 1 ]
[ "${pid:-0}" -gt 1 ] && node kill -9 "$pid"
check "a killed host is replaced once its lease ran out" until_ok 40 held_by_other haven "$haven"
took=$(($(now) - t)); echo "     after $took ms"
check "not before the lease ran out (it had 10 to 15 s left)" [ "$took" -gt 9000 ]
haven=$(holder haven)
check "the site is back through the gateways, on the new host" until_ok 15 page

# ---- F19: a drained host --------------------------------------------------
# A crossing to it that nobody will ever commit, as M3 would leave open.
sql "INSERT INTO mesh_transfer (id, state, src_host, src_place, src_instance, src_epoch, dst_host, dst_place, dst_instance, dst_epoch, members, expires_ms)
  VALUES ('check-$haven', 'reserved', '$space', 'space', 0, 1, '$haven', 'haven', 0, 1, '[]', extract(epoch FROM clock_timestamp())::bigint * 1000 + 600000)" >/dev/null
check "the new holder takes connections" until_ok 20 is 1 endpoints haven
k scale deploy/sector-haven --replicas=1 >/dev/null # Kubernetes removes the one that is not ready
check "back to one pod" until_ok 60 one_pod haven
check "it is still the same host" is "$haven" holder haven
t=$(now)
k rollout restart deploy/sector-haven >/dev/null
check "F19 a stopped host says it is draining" until_ok 20 is draining state "$haven"
check "F19 the next one has the place" until_ok 40 held_by_other haven "$haven"
echo "     after $(($(now) - t)) ms"
check "F19 its open crossing was aborted" is aborted sql "SELECT state FROM mesh_transfer WHERE id = 'check-$haven'"
sql "DELETE FROM mesh_transfer WHERE id = 'check-$haven'" >/dev/null
check "ready again" until_ok 30 one_pod haven

# ---- a gateway goes ---------------------------------------------------------
k delete "$(k get pods -l app.kubernetes.io/name=gateway -o name | head -1)" --wait=false >/dev/null
check "one gateway gone: the site still answers" until_ok 5 page
check "two gateways again" until_ok 40 is 2 gateways

check "the other sector noticed nothing" is "$space" holder space
[ "$fails" = 0 ] && echo "OVERALL: PASS" || { echo "OVERALL: FAIL ($fails)"; exit 1; }
