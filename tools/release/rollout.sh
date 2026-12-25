#!/usr/bin/env bash
# Wait for a rollout; undo it only if it is this run's (#152, reviews of
# #158). Shared by the production deploy and the kind rehearsal; the step
# after it is tools/release/smoke.sh.
#
#   tools/release/rollout.sh [--context <ctx>] [--namespace <ns>] [--timeout 180s] \
#     --baseline <file> --applied <file> [--applied-image <deployment>=<image>]... <deployment>...
#
# For each deployment in order, `kubectl rollout status`:
#   complete            -> next
#   did not complete    -> diagnostics, then guarded undo (lib-deploy.sh,
#                          THE RULE: only a changed revision running the
#                          image this run applied, explicitly back to the
#                          baseline revision, verified by image)
#   status unreadable   -> retried; still unreadable: NO undo, exit 4
# One that fails takes all of this run's with it: every deployment with an
# --applied-image is undone, `server` last (lib-deploy.sh, SEVERAL AT ONCE).
# A deployment without --applied-image is never undone automatically (its
# ownership cannot be confirmed): exit 4 and the RUNBOOK by-hand path.
# Exit codes: lib-deploy.sh (0, 1 verified undo, 3 incomplete, 4 no undo).
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=tools/release/lib-deploy.sh
. "$HERE/lib-deploy.sh"

TIMEOUT=180s BASELINE="" APPLIED_FILE="" DEPLOYS=()
declare -A APPLIED=()
usage() { echo "usage: $0 [--context c] [--namespace ns] [--timeout 180s] --baseline <file> --applied <file> [--applied-image d=image]... <deployment>..." >&2; exit 2; }
while [ $# -gt 0 ]; do
  case "$1" in
    --context) CONTEXT=$2; shift 2 ;;
    --namespace) NS=$2; shift 2 ;;
    --timeout) TIMEOUT=$2; shift 2 ;;
    --baseline) BASELINE=$2; shift 2 ;;
    --applied) APPLIED_FILE=$2; shift 2 ;;
    --applied-image) [[ $2 == *=* ]] || usage; APPLIED[${2%%=*}]=${2#*=}; shift 2 ;;
    -*) usage ;;
    *) DEPLOYS+=("$1"); shift ;;
  esac
done
[ ${#DEPLOYS[@]} -gt 0 ] || usage
[ -r "$BASELINE" ] || { echo "rollout: --baseline <file> is required (tools/release/baseline.sh, before the apply)" >&2; exit 2; }
# --applied must be given; the file may be missing (record not established
# -> any undo is refused with exit 4).
[ -n "$APPLIED_FILE" ] || { echo "rollout: --applied <file> is required (tools/release/baseline.sh --after-apply, right after the apply)" >&2; exit 2; }

for d in "${DEPLOYS[@]}"; do
  wait_rollout "$d" "$TIMEOUT"; rc=$?
  case $rc in
    0) continue ;;
    2)
      echo "::error::no undo: the rollout status of deploy/$d could not be read (API or connection errors), so a failed rollout cannot be told from an unreachable cluster"
      diag "$d"
      exit 4 ;;
  esac
  echo "::error::rollout of deploy/$d did not complete within $TIMEOUT"
  diag "$d"
  if [ -z "${APPLIED[$d]:-}" ]; then
    guarded_undo "$d" "$BASELINE" "$APPLIED_FILE" "" "$TIMEOUT"; exit $?
  fi
  pairs=()
  for o in "${DEPLOYS[@]}"; do [ -z "${APPLIED[$o]:-}" ] || pairs+=("$o=${APPLIED[$o]}"); done
  undo_all "$d" "$BASELINE" "$APPLIED_FILE" "$TIMEOUT" "${pairs[@]}"
  exit $?
done
echo "rollout complete: ${DEPLOYS[*]}"
