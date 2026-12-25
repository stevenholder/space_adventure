#!/usr/bin/env bash
# The /version smoke check, shared by production and the kind rehearsal
# (#152, reviews of #158): the cluster must serve THIS build. If it does
# not, the server Deployment is undone -- but only if the change is this
# run's (tools/release/lib-deploy.sh, THE RULE): a no-op rollout, an
# unreadable cluster or someone else's change is reported and left alone.
# Any failure exits non-zero, which fails the job, so the client release
# never runs.
#
#   tools/release/smoke.sh --expect <build-id> --baseline <file> --applied <file> --applied-image <image> \
#     [--context <ctx>] [--namespace <ns>] [--deployment server] [--timeout 180s]
#
# --hosts: the hosts of the mesh (deployments and Services of the same name),
# asked first, each for itself; `server` is then the gateway, whose /version is
# Haven's host's. All run the one image, and all are undone together.
#
# --context empty (default) = kubectl's current context (what
# `tailscale configure kubeconfig` sets in the production job).
# Exit codes: lib-deploy.sh (0 passed, 1 verified undo, 3 incomplete,
# 4 no undo attempted).
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=tools/release/lib-deploy.sh
. "$HERE/lib-deploy.sh"

EXPECT="" BASELINE="" APPLIED_FILE="" APPLIED="" DEPLOY=server HOSTS=() TIMEOUT=180s
SMOKE_TRIES=${SMOKE_TRIES:-3}
usage() { echo "usage: $0 --expect <build-id> --baseline <file> --applied <file> --applied-image <image> [--context c] [--namespace ns] [--deployment d] [--hosts "h1 h2"] [--timeout t]" >&2; exit 2; }
while [ $# -gt 0 ]; do
  case "$1" in
    --expect) EXPECT=$2; shift 2 ;;
    --baseline) BASELINE=$2; shift 2 ;;
    --applied) APPLIED_FILE=$2; shift 2 ;;
    --applied-image) APPLIED=$2; shift 2 ;;
    --context) CONTEXT=$2; shift 2 ;;
    --namespace) NS=$2; shift 2 ;;
    --deployment) DEPLOY=$2; shift 2 ;;
    --hosts) read -ra HOSTS <<<"$2"; shift 2 ;;
    --timeout) TIMEOUT=$2; shift 2 ;;
    *) usage ;;
  esac
done
[ -n "$EXPECT" ] && [ -n "$APPLIED" ] && [ -n "$APPLIED_FILE" ] || usage
[ -r "$BASELINE" ] || { echo "smoke: --baseline <file> is required (tools/release/baseline.sh, before the apply)" >&2; exit 2; }

# --quiet, or kubectl's own "pod deleted" chatter lands in $got and
# a correct deploy fails its own smoke (it did — versions matched).
# -w '\n': /version has no trailing newline. When the runner may not
# attach to the pod, kubectl falls back to streaming its logs and the
# output can arrive twice -- "6ef836b6ef836b" failed a correct deploy
# and rolled it back (2026-10-01). One line per copy; keep the first.
for t in "${HOSTS[@]}" "$DEPLOY"; do
got=""
for ((i = 1; i <= SMOKE_TRIES; i++)); do
  got=$(k run "smoke-$RANDOM" --rm -i --quiet --restart=Never \
    --image=curlimages/curl:8.10.1 -- -sf -w '\n' "http://$t:8080/version" | head -1 || true)
  # An empty answer is "could not ask" (pod not scheduled, image pull,
  # attach error), not a verdict: ask again before deciding.
  [ -n "$got" ] && break
  echo "smoke: no answer from /version (attempt $i/$SMOKE_TRIES)"
  [ "$i" -lt "$SMOKE_TRIES" ] && sleep "$READ_SLEEP"
done
echo "$t serves: ${got:-<no answer>}, expected: $EXPECT"
[ "$got" = "$EXPECT" ] || break
done
if [ "$got" = "$EXPECT" ]; then
  echo "smoke passed"
  exit 0
fi
if [ -z "$got" ]; then
  echo "::error::no undo: /version of $t could not be read, which is not proof the build is wrong. Check by hand (RUNBOOK \"No undo was attempted\")"
  diag "$t"
  exit 4
fi
echo "::error::smoke failed ($t serves '$got', expected '$EXPECT')"
pairs=()
for d in "${HOSTS[@]}" "$DEPLOY"; do pairs+=("$d=$APPLIED"); done
undo_all "$t" "$BASELINE" "$APPLIED_FILE" "$TIMEOUT" "${pairs[@]}"
exit $?
