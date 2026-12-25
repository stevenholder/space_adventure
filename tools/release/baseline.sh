#!/usr/bin/env bash
# Record what the cluster runs BEFORE this run changes it (#152, second
# review of #158). rollout.sh and smoke.sh undo only to this baseline, and
# only a change this run made (tools/release/lib-deploy.sh, THE RULE).
#
#   tools/release/baseline.sh [--context <ctx>] [--namespace <ns>] --out <file> <deployment>...
#   tools/release/baseline.sh [--context <ctx>] [--namespace <ns>] --after-apply \
#     --baseline <file> --response <file> --out <file> <deployment>...
#
# --after-apply records the APPLIED state: run it after tools/release/
# apply.sh, before waiting on the rollout. For each deployment it accepts
# a record only if the generation the API server returned for OUR write
# (--response, from apply.sh) explains everything:
#   * the response generation is the baseline's (a no-op write) or the
#     baseline's + 1 (our write, and nobody else's in between);
#   * if it is the baseline's + 1, the response also says that OUR write
#     changed the pod template (apply.sh, "template"). If it does not, the
#     + 1 is somebody's restart, scale or edit from just before an unchanged
#     write of ours, or a change of ours that made no revision (#159);
#   * once the controller has settled (observedGeneration >= generation),
#     metadata.generation EQUALS the response generation -- higher means
#     someone wrote after us (a restart, scale, edit), and that state is
#     not ours to undo. Revision, generation and image come from that one
#     GET, so the pair is consistent. The revision must be the one made for
#     this template: a Recreate deployment makes it only after the old pod
#     has gone (lib-deploy.sh, read_settled_state).
# Otherwise that deployment gets no record: the run goes on, but a later
# failure is "no undo" (exit 4). Always exits 0.
#
# --may-create "<deployment>...": these too, and they may not exist yet (the
# hosts of the mesh in the first release that has them, or a new place). That is
# recorded as revision 0, generation 0, image "new", so the write that makes one
# is "the baseline's + 1" as well, and its undo is a delete.
#
# One line per deployment: name, deployment.kubernetes.io/revision,
# generation, container image(s) -- tab-separated. If any deployment's state
# cannot be read (retried), exit 1 BEFORE anything is applied: a run that
# does not know what it is replacing must not replace it.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=tools/release/lib-deploy.sh
. "$HERE/lib-deploy.sh"

OUT="" DEPLOYS=() NEW=() AFTER=false BASEF="" RESPF=""
while [ $# -gt 0 ]; do
  case "$1" in
    --context) CONTEXT=$2; shift 2 ;;
    --namespace) NS=$2; shift 2 ;;
    --out) OUT=$2; shift 2 ;;
    --after-apply) AFTER=true; shift ;;
    --baseline) BASEF=$2; shift 2 ;;
    --response) RESPF=$2; shift 2 ;;
    --may-create) read -ra NEW <<<"$2"; shift 2 ;;
    -*) echo "usage: $0 [--context c] [--namespace ns] [--after-apply --baseline <f> --response <f>] --out <file> <deployment>..." >&2; exit 2 ;;
    *) DEPLOYS+=("$1"); shift ;;
  esac
done
DEPLOYS=("${NEW[@]}" "${DEPLOYS[@]}")
[ -n "$OUT" ] && [ ${#DEPLOYS[@]} -gt 0 ] || { echo "baseline: --out and at least one deployment are required" >&2; exit 2; }

tmp=$(mktemp)
if [ "$AFTER" = true ]; then
  [ -n "$BASEF" ] && [ -n "$RESPF" ] || { echo "baseline --after-apply: --baseline and --response are required" >&2; exit 2; }
  rm -f "$OUT"
  for d in "${DEPLOYS[@]}"; do
    no() { echo "::warning::applied record: deploy/$d: $1 — no applied record; a later failure will NOT be undone automatically (exit 4)"; }
    resp=$(awk -F'\t' -v d="$d" '$1 == d { print $2 }' "$RESPF" 2>/dev/null)
    if ! [[ $resp =~ ^[0-9]+$ ]]; then no "the write's response carried no generation"; continue; fi
    if ! base=$(baseline_of "$BASEF" "$d"); then no "no baseline"; continue; fi
    IFS=$'\t' read -r _ b_gen _ <<<"$base"
    if [ "$resp" -ne "$b_gen" ] && [ "$resp" -ne $((b_gen + 1)) ]; then
      no "our write returned generation $resp, baseline was $b_gen: another write landed between the baseline and ours"; continue
    fi
    if [ "$resp" -ne "$b_gen" ] && [ "$(awk -F'\t' -v d="$d" '$1 == d { print $3 }' "$RESPF")" != template ]; then
      no "our write did not change the pod template, yet the generation went from $b_gen to $resp: a revision made meanwhile is somebody else's"; continue
    fi
    if ! st=$(read_settled_state "$d"); then no "did not settle (observedGeneration < generation, or no revision with its template yet: is the old pod still stopping?) or could not be read"; continue; fi
    IFS=$'\t' read -r rev gen img <<<"$st"
    if [ "$gen" != "$resp" ]; then
      no "generation is $gen but our write returned $resp: someone wrote after us"; continue
    fi
    printf '%s\t%s\n' "$d" "$st" >>"$tmp"
    echo "applied deploy/$d: revision $rev, generation $gen (= our write's response; baseline generation $b_gen), image $img"
  done
  if [ -s "$tmp" ]; then mv "$tmp" "$OUT"; else rm -f "$tmp"; fi
  exit 0
fi
for d in "${DEPLOYS[@]}"; do
  if [[ " ${NEW[*]} " == *" $d "* ]] && not_there "$d"; then
    printf '%s\t0\t0\tnew\n' "$d" >>"$tmp"
    echo "baseline deploy/$d: not there yet"
    continue
  fi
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
