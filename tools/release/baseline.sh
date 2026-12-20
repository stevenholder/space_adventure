#!/usr/bin/env bash
# Record what the cluster runs BEFORE this run changes it (#152, second
# review of #158). rollout.sh and smoke.sh undo only to this baseline, and
# only a change this run made (tools/release/lib-deploy.sh, THE RULE).
#
#   tools/release/baseline.sh [--context <ctx>] [--namespace <ns>] --out <file> <deployment>...
#
# One line per deployment: name, deployment.kubernetes.io/revision,
# generation, container image(s) -- tab-separated. If any deployment's state
# cannot be read (retried), exit 1 BEFORE anything is applied: a run that
# does not know what it is replacing must not replace it.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=tools/release/lib-deploy.sh
. "$HERE/lib-deploy.sh"

OUT="" DEPLOYS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --context) CONTEXT=$2; shift 2 ;;
    --namespace) NS=$2; shift 2 ;;
    --out) OUT=$2; shift 2 ;;
    -*) echo "usage: $0 [--context c] [--namespace ns] --out <file> <deployment>..." >&2; exit 2 ;;
    *) DEPLOYS+=("$1"); shift ;;
  esac
done
[ -n "$OUT" ] && [ ${#DEPLOYS[@]} -gt 0 ] || { echo "baseline: --out and at least one deployment are required" >&2; exit 2; }

tmp=$(mktemp)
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
