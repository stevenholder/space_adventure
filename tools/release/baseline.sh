#!/usr/bin/env bash
# Record what the cluster runs BEFORE this run changes it (#152, second
# review of #158). rollout.sh and smoke.sh undo only to this baseline, and
# only a change this run made (tools/release/lib-deploy.sh, THE RULE).
#
#   tools/release/baseline.sh [--context <ctx>] [--namespace <ns>] [--after-apply] --out <file> <deployment>...
#
# --after-apply records the APPLIED state instead: run it right after the
# apply / set image, before waiting on the rollout. It waits (bounded) until
# the controller has observed the new spec, so the revision is the one THIS
# apply produced (a no-op apply legitimately leaves it equal to the
# baseline). If that cannot be established it warns, writes no file and
# exits 0: the run goes on, but any later failure is "no undo" (exit 4).
#
# One line per deployment: name, deployment.kubernetes.io/revision,
# generation, container image(s) -- tab-separated. If any deployment's state
# cannot be read (retried), exit 1 BEFORE anything is applied: a run that
# does not know what it is replacing must not replace it.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=tools/release/lib-deploy.sh
. "$HERE/lib-deploy.sh"

OUT="" DEPLOYS=() AFTER=false
while [ $# -gt 0 ]; do
  case "$1" in
    --context) CONTEXT=$2; shift 2 ;;
    --namespace) NS=$2; shift 2 ;;
    --out) OUT=$2; shift 2 ;;
    --after-apply) AFTER=true; shift ;;
    -*) echo "usage: $0 [--context c] [--namespace ns] --out <file> <deployment>..." >&2; exit 2 ;;
    *) DEPLOYS+=("$1"); shift ;;
  esac
done
[ -n "$OUT" ] && [ ${#DEPLOYS[@]} -gt 0 ] || { echo "baseline: --out and at least one deployment are required" >&2; exit 2; }

tmp=$(mktemp)
if [ "$AFTER" = true ]; then
  rm -f "$OUT"
  for d in "${DEPLOYS[@]}"; do
    if ! st=$(read_settled_state "$d"); then
      rm -f "$tmp"
      echo "::warning::applied record: deploy/$d did not settle (observedGeneration < generation, or no revision) or could not be read: no applied record. The run continues; a later failure will NOT be undone automatically (exit 4)"
      exit 0
    fi
    printf '%s\t%s\n' "$d" "$st" >>"$tmp"
    IFS=$'\t' read -r rev gen img <<<"$st"
    echo "applied deploy/$d: revision $rev, generation $gen, image $img"
  done
  mv "$tmp" "$OUT"
  exit 0
fi
for d in "${DEPLOYS[@]}"; do
  if ! st=$(read_state "$d"); then
    rm -f "$tmp"
    echo "::error::baseline: cannot read deploy/$d (API unreachable, or it does not exist): nothing applied. A first-ever deploy is done by hand (RUNBOOK \"By hand\")"
    exit 1
  fi
  printf '%s\t%s\n' "$d" "$st" >>"$tmp"
  IFS=$'\t' read -r rev gen img <<<"$st"
  echo "baseline deploy/$d: revision $rev, generation $gen, image $img"
done
mv "$tmp" "$OUT"
