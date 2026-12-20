#!/usr/bin/env bash
# Wait for a rollout, or undo it (#152, review of #158). Shared by the
# production deploy and the kind rehearsal; the step after it is
# tools/release/smoke.sh.
#
#   tools/release/rollout.sh [--context <ctx>] [--namespace <ns>] [--timeout 180s] <deployment>...
#
# For each deployment in order: `kubectl rollout status`. If one times out
# or fails (ImagePullBackOff, CrashLoopBackOff, a probe that never passes),
# print what the cluster is doing -- revision history, the image of every
# revision, the pods and their states -- then `rollout undo` THAT
# deployment, wait for the undo, say whether it completed, and exit 1.
# A failed rollout never reaches the smoke check, so this is the only
# automatic undo on that path. docs/RUNBOOK.md "Rollout failed" / "Undo
# did not complete" is the by-hand follow-up.
set -uo pipefail

CONTEXT="" NS=space-adventure TIMEOUT=180s DEPLOYS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --context) CONTEXT=$2; shift 2 ;;
    --namespace) NS=$2; shift 2 ;;
    --timeout) TIMEOUT=$2; shift 2 ;;
    -*) echo "usage: $0 [--context c] [--namespace ns] [--timeout 180s] <deployment>..." >&2; exit 2 ;;
    *) DEPLOYS+=("$1"); shift ;;
  esac
done
[ ${#DEPLOYS[@]} -gt 0 ] || { echo "rollout: name at least one deployment" >&2; exit 2; }

k() { if [ -n "$CONTEXT" ]; then kubectl --context "$CONTEXT" -n "$NS" "$@"; else kubectl -n "$NS" "$@"; fi; }

state() { # deployment
  echo "--- $1: revision history"
  k rollout history "deploy/$1" || true
  echo "--- $1: image per revision (ReplicaSets)"
  k get rs -l "app.kubernetes.io/name=$1" \
    -o custom-columns='REVISION:.metadata.annotations.deployment\.kubernetes\.io/revision,REPLICASET:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas,DESIRED:.spec.replicas' || true
  echo "--- $1: pods"
  k get pods -l "app.kubernetes.io/name=$1" \
    -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[0].image,PHASE:.status.phase,READY:.status.containerStatuses[0].ready,WAITING:.status.containerStatuses[0].state.waiting.reason,RESTARTS:.status.containerStatuses[0].restartCount' || true
}

for d in "${DEPLOYS[@]}"; do
  if k rollout status "deploy/$d" --timeout="$TIMEOUT"; then
    continue
  fi
  echo "::error::rollout of deploy/$d did not complete within $TIMEOUT — undoing it"
  state "$d"
  if ! k rollout undo "deploy/$d"; then
    echo "::error::rollout undo of deploy/$d FAILED to start — recover by hand (docs/RUNBOOK.md \"Undo did not complete\")"
    exit 1
  fi
  if k rollout status "deploy/$d" --timeout="$TIMEOUT"; then
    img=$(k get "deploy/$d" -o jsonpath='{.spec.template.spec.containers[0].image}')
    echo "undo of deploy/$d completed: serving $img again"
  else
    echo "::error::undo of deploy/$d did NOT complete within $TIMEOUT — recover by hand (docs/RUNBOOK.md \"Undo did not complete\")"
    state "$d"
  fi
  exit 1
done
echo "rollout complete: ${DEPLOYS[*]}"
