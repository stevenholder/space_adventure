#!/usr/bin/env bash
# This run's ONE write to the cluster, the generation the API server gave
# it (#152, fourth review of #158), and whether it changed the pod template
# (#159).
#
#   tools/release/apply.sh [--context <ctx>] [--namespace <ns>] --response <file> \
#     --kustomize <dir> <deployment>...                         # production
#   tools/release/apply.sh [--context <ctx>] [--namespace <ns>] --response <file> \
#     --set-image <deployment> <container>=<image>               # rehearsal
#
# The write is made with `-o json`, so the API server's RESPONSE to it says
# which metadata.generation this write produced. That -- never a later
# read -- is what baseline.sh --after-apply matches against: a restart or
# any other write that lands after ours raises the generation past it, and
# ownership is then refused (lib-deploy.sh, THE RULE).
#
# The generation alone cannot tell our write from somebody's restart just
# before it when ours changed nothing: both leave the baseline's + 1. So the
# write is made under a field manager of its own, a new name every time. The
# API server lists under it (metadata.managedFields) exactly the fields this
# write changed; the pod template there is the proof that WE changed it.
#
# --response gets one line per deployment: name<TAB>generation<TAB>template
# (our write changed the pod template) or "same" (it did not). A
# deployment whose generation cannot be extracted gets no line (so no
# applied record, so no automatic undo), with a warning. A failed write
# exits non-zero, like the bare kubectl did.
#
# Measured on kind (QA-STATUS): `apply -o json` returns a List of every
# object with its stored metadata.generation, changed or not;
# `set image -o json` returns the patched Deployment, or NOTHING when the
# image is already set (kubectl skips the patch) -- then no line.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=tools/release/lib-deploy.sh
. "$HERE/lib-deploy.sh"

RESP="" KDIR="" SETDEP="" SETARG="" DEPLOYS=()
usage() { echo "usage: $0 [--context c] [--namespace ns] --response <file> (--kustomize <dir> <deployment>... | --set-image <deployment> <container>=<image>)" >&2; exit 2; }
while [ $# -gt 0 ]; do
  case "$1" in
    --context) CONTEXT=$2; shift 2 ;;
    --namespace) NS=$2; shift 2 ;;
    --response) RESP=$2; shift 2 ;;
    --kustomize) KDIR=$2; shift 2 ;;
    --set-image) SETDEP=${2:-}; SETARG=${3:-}; [ $# -ge 3 ] || usage; shift 3 ;;
    -*) usage ;;
    *) DEPLOYS+=("$1"); shift ;;
  esac
done
[ -n "$RESP" ] || usage
if [ -n "$KDIR" ]; then
  [ -z "$SETDEP" ] && [ ${#DEPLOYS[@]} -gt 0 ] || usage
elif [ -n "$SETDEP" ]; then
  [[ $SETARG == *=* ]] && [ ${#DEPLOYS[@]} -eq 0 ] || usage
  DEPLOYS=("$SETDEP")
else
  usage
fi

# Never used before, so nothing listed under it is from an earlier write.
MANAGER="sunward-release-$(python3 -c 'import uuid; print(uuid.uuid4().hex)')" || exit 1
WRITE=(--field-manager="$MANAGER" --show-managed-fields -o json)

json=$(mktemp)
trap 'rm -f "$json"' EXIT
if [ -n "$KDIR" ]; then
  k apply -k "$KDIR" "${WRITE[@]}" >"$json" || { echo "::error::kubectl apply -k $KDIR failed"; exit 1; }
else
  k set image "deploy/$SETDEP" "$SETARG" "${WRITE[@]}" >"$json" || { echo "::error::kubectl set image deploy/$SETDEP failed"; exit 1; }
fi

# Human-readable log (what plain `kubectl apply` would have said, plus the
# generation), then the response file.
python3 - "$json" "$RESP" "$MANAGER" "${DEPLOYS[@]}" <<'PY'
import json, sys
path, out, manager, wanted = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
try:
    text = open(path).read()
    doc = json.loads(text) if text.strip() else {}
except ValueError as e:
    print(f"::warning::the write's response is not JSON ({e}); no generation recorded")
    doc = {}
items = doc.get("items", [doc]) if doc else []
found = {}
for o in items:
    md = o.get("metadata") or {}
    kind, name, gen = o.get("kind"), md.get("name"), md.get("generation")
    print(f"{(kind or '?').lower()}/{name} applied" + (f" (generation {gen})" if gen is not None else ""))
    if kind == "Deployment" and isinstance(gen, int):
        ours = any(m.get("manager") == manager
                   and "f:template" in ((m.get("fieldsV1") or {}).get("f:spec") or {})
                   for m in md.get("managedFields") or [])
        found[name] = (gen, "template" if ours else "same")
with open(out, "w") as f:
    for d in wanted:
        if d in found:
            gen, what = found[d]
            f.write(f"{d}\t{gen}\t{what}\n")
            print(f"response: deploy/{d} generation {gen}, pod template " +
                  ("changed by this write" if what == "template" else "not changed by this write"))
        else:
            print(f"::warning::response: no generation for deploy/{d} in the write's response (unchanged set image, or unparseable): no applied record, no automatic undo")
PY
