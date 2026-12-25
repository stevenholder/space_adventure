#!/usr/bin/env bash
# The long run of docs/SERVER-MESH.md "Load and faults" on a real cluster: two
# hosts, two gateways, a Postgres of its own and the pilots, all in a namespace
# this script makes and deletes. It touches nothing outside that namespace and
# pushes no image: the binaries are copied into plain Alpine pods.
#
#   KUBECONFIG=… HOSTS_ON=node2 REST_ON=node4 MINUTES=30 test/mesh-cluster.sh
#
# RUN=limits measures instead how many players a place, open space, the gateway
# and the line take (docs/PLAYER-LIMITS.md "What the nodes take"), about 9 min.
#
# PILOTS (48) fly to and fro, CROWD (24) more fight at Haven. The report goes
# to OUT (default: a new directory). Never run it on a node that serves players.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${HOSTS_ON:?the node for the two hosts}" "${REST_ON:?the node for everything else}"
MINUTES=${MINUTES:-30} PILOTS=${PILOTS:-48} CROWD=${CROWD:-24}
NS=mesh-load-$(date +%s) OUT=${OUT:-$(mktemp -d)}
k() { MSYS_NO_PATHCONV=1 kubectl -n "$NS" "$@"; }
echo "namespace $NS, report in $OUT"
for c in server gateway meshload; do CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -C server -ldflags '-s -w' -o "$OUT/$c" "./cmd/$c"; done

trap 'for p in haven space gw1 gw2; do k logs $p >"$OUT/$p.log" 2>/dev/null || true; done; kubectl delete namespace "$NS" --wait=true --timeout=120s; rm -f "$OUT"/{server,gateway,meshload}' EXIT
kubectl create namespace "$NS" >/dev/null

# pod <name> <node> <cpu> <memory> <arguments of its binary> [env …]
pod() {
  local name=$1 node=$2 cpu=$3 mem=$4 run=$5; shift 5
  local env=''; for e in "$@"; do env+="{name: ${e%%=*}, value: \"${e#*=}\"}, "; done
  cat <<YAML
---
apiVersion: v1
kind: Service
metadata: {name: $name}
spec: {clusterIP: None, selector: {app: $name}, publishNotReadyAddresses: true}
---
apiVersion: v1
kind: Pod
metadata: {name: $name, labels: {app: $name}}
spec:
  nodeName: $node
  terminationGracePeriodSeconds: 5
  automountServiceAccountToken: false
  containers:
    - name: it
      image: ${IMAGE:-alpine:3.20}
      command: ["sh", "-c", "until [ -e /work/ready ]; do sleep 1; done; exec $run"]
      env: [$env]
      resources: {requests: {cpu: 50m, memory: 32Mi}, limits: {cpu: "$cpu", memory: $mem}}
      volumeMounts: [{name: work, mountPath: /work}]
  volumes: [{name: work, emptyDir: {}}]
YAML
}
SECRET=$(head -c 24 /dev/urandom | base64 | tr -d '/+=')
DB="DATABASE_URL=postgres://test:$SECRET@db:5432/test?sslmode=disable"
host() { pod "$1" "$HOSTS_ON" ${HOST_CPU:-1500m} 512Mi '/work/server -listen :8080 -metrics :9100' "$DB" "SA_MESH_SECRET=$SECRET" SA_MESH=1 SA_MESH_PLACE=$1 \
  SA_MESH_ADDR=$1:8090 SA_MESH_LISTEN=:8090 SA_MESH_CAPACITY=${CAPACITY:-128} SA_GUESTS=1 SA_ORBITAL_TRAINING=0 \
  SA_START=credits=3000,ammo.cell=120,ship.v1=1,weapon.pulse=1,weapon.dmr=1; }
{
  IMAGE=postgres:17-alpine pod db "$REST_ON" 1 512Mi 'docker-entrypoint.sh postgres -c max_connections=200' POSTGRES_USER=test "POSTGRES_PASSWORD=$SECRET" PGDATA=/work/data
  host haven; host space
  for g in gw1 gw2; do pod $g "$REST_ON" ${GATEWAY_CPU:-500m} 128Mi '/work/gateway -listen :8080 -metrics :9100' "$DB" "SA_MESH_SECRET=$SECRET" SA_GATEWAY_HOME=haven SA_LIMITS_FILE=/work/$g.json; done
  pod load "$REST_ON" ${LOAD_CPU:-1500m} 512Mi 'sleep 86400' "$DB"
} | k apply -f - >/dev/null
k wait --for=condition=Ready pod --all --timeout=120s >/dev/null
put() { k exec -i "$1" -- sh -c "cat > /work/$2 && chmod +x /work/$2 && touch /work/ready" <"$OUT/$2"; }
k exec db -- touch /work/ready
until k exec db -- pg_isready -h 127.0.0.1 -U test >/dev/null 2>&1; do sleep 1; done
put haven server & put space server & put load meshload & wait
ready() { for _ in $(seq 60); do k exec load -- wget -qO- "http://$1" >/dev/null 2>&1 && return; sleep 1; done; echo "$1 is not ready"; k logs "${1%%:*}" | tail -5; return 1; }
ready haven:9100/readyz; ready space:9100/readyz
put gw1 gateway & put gw2 gateway & wait
ready gw1:9100/readyz; ready gw2:9100/readyz
kubectl top nodes | tee "$OUT/nodes.txt" || true

if [ "${RUN:-mesh}" = limits ]; then
  # gw1 lets everybody in; the host's CAPACITY must too. In gw2's file a crowd
  # fills the game.
  k exec gw1 -- sh -c 'echo "{\"players\": 1000}" > /work/gw1.json'; sleep 12 # it is read every 10 s
  crowd() { # <n> <mix> <gateway> <label>
    local from; from=$(cpu "$3")
    k exec load -- /work/meshload -remote -url "ws://$3:8080/ws" -metrics http://haven:9100/metrics -n "$1" -mix "$2" -dur "${SECONDS_EACH:-25}s" -label "$4" 2>>"$OUT/limits.log"
    echo "{\"label\": \"$3 for $1 $2\", \"cpu_seconds_from_the_first_login\": $(awk "BEGIN { print $(cpu "$3") - $from }")}"
  }
  cpu() { k exec load -- wget -qO- "http://$1:9100/metrics" | awk '/^process_cpu_seconds_total/ { print $2 }'; }
  {
    # First, on an empty port: the ships the crowds leave stand in the way.
    k exec load -- /work/meshload cross -remote -url ws://gw1:8080/ws -metrics http://haven:9100/metrics,http://space:9100/metrics \
      -n "${PILOTS_MANY:-64}" -crossings 0 -dur "${PILOTS_FOR:-240}s" -label "pilots" 2>>"$OUT/limits.log" || true; sleep 12
    for n in ${CROWDS:-64 96 128}; do crowd "$n" fight gw1 "$n fighting at Haven"; sleep 12; done
    crowd 64 crowd gw1 "64 walking at Haven"; sleep 12
    k exec gw2 -- sh -c 'echo "{\"players\": 64}" > /work/gw2.json'; sleep 12
    crowd 64 fight gw2 "64 fighting, 1000 in the line" & c=$!
    sleep 20
    k exec load -- /work/meshload line -remote -url ws://gw2:8080/ws -n 1000 -dur 20s
    wait $c
  } | tee "$OUT/limits.json"
  echo "report in $OUT"
  exit
fi

k exec load -- /work/meshload cross -remote -url ws://gw1:8080/ws,ws://gw2:8080/ws -metrics http://haven:9100/metrics,http://space:9100/metrics \
  -n "$PILOTS" -crossings 0 -dur "$((MINUTES + 6))m" -label "$MINUTES minutes on a cluster" >"$OUT/cross.json" 2>"$OUT/cross.log" &
pilots=$!
# The crowd comes when every pilot has left the landing area; it is measured on
# Haven, through a gateway like the pilots.
for _ in $(seq 60); do
  [ "$(tail -1 "$OUT/cross.log" | sed -n 's/.* \([0-9]*\) logins.*/\1/p')" -ge "$PILOTS" ] 2>/dev/null && break; sleep 5
done
k exec load -- /work/meshload -remote -url ws://gw2:8080/ws -metrics http://haven:9100/metrics -n "$CROWD" -mix fight -dur "${MINUTES}m" -label "crowd at Haven" >"$OUT/crowd.json" 2>"$OUT/crowd.log" || true
wait $pilots && ok=0 || ok=$?
for p in haven space gw1 gw2 db; do k get pod $p -o jsonpath='{.metadata.name} restarts {.status.containerStatuses[0].restartCount}{"\n"}'; done
kubectl top nodes | tee -a "$OUT/nodes.txt" || true
echo "meshload cross ended with $ok; report in $OUT"
exit "$ok"
