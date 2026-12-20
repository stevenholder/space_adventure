#!/usr/bin/env bash
# The /version smoke check, shared by production and the kind rehearsal
# (#152): the cluster must serve THIS build, or the server Deployment is
# rolled back and the script exits 1 -- which fails the job, so the client
# release never runs.
#
#   tools/release/smoke.sh --expect <build-id> [--context <ctx>] [--namespace <ns>]
#
# --context empty (default) = kubectl's current context (what
# `tailscale configure kubeconfig` sets in the production job).
set -uo pipefail

EXPECT="" CONTEXT="" NS=space-adventure
while [ $# -gt 0 ]; do
  case "$1" in
    --expect) EXPECT=$2; shift 2 ;;
    --context) CONTEXT=$2; shift 2 ;;
    --namespace) NS=$2; shift 2 ;;
    *) echo "usage: $0 --expect <build-id> [--context <ctx>] [--namespace <ns>]" >&2; exit 2 ;;
  esac
done
[ -n "$EXPECT" ] || { echo "smoke: --expect is required" >&2; exit 2; }

k() { if [ -n "$CONTEXT" ]; then kubectl --context "$CONTEXT" -n "$NS" "$@"; else kubectl -n "$NS" "$@"; fi; }

# --quiet, or kubectl's own "pod deleted" chatter lands in $got and
# a correct deploy fails its own smoke (it did — versions matched).
# -w '\n': /version has no trailing newline. When the runner may not
# attach to the pod, kubectl falls back to streaming its logs and the
# output can arrive twice -- "6ef836b6ef836b" failed a correct deploy
# and rolled it back (2026-10-01). One line per copy; keep the first.
got=$(k run "smoke-$RANDOM" --rm -i --quiet --restart=Never \
  --image=curlimages/curl:8.10.1 -- -sf -w '\n' http://server:8080/version | head -1 || true)
echo "cluster serves: $got, expected: $EXPECT"
if [ "$got" = "$EXPECT" ]; then
  echo "smoke passed"
  exit 0
fi

echo "::error::smoke failed (serves '$got', expected '$EXPECT') — rolling back"
before=$(k get deploy/server -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision} {.spec.template.spec.containers[0].image}')
if k rollout undo deploy/server; then
  k rollout status deploy/server --timeout=180s || true
  after=$(k get deploy/server -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision} {.spec.template.spec.containers[0].image}')
  echo "rolled back: revision/image '$before' -> '$after'"
else
  echo "::error::rollout undo failed — check the cluster by hand (docs/RUNBOOK.md \"Roll back\")"
fi
exit 1
