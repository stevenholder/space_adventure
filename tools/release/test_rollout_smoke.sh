#!/usr/bin/env bash
# Offline test of baseline.sh, rollout.sh and smoke.sh (#152, second review
# of #158): THE RULE in lib-deploy.sh -- undo only a revision this run
# created, explicitly to the baseline, verified by image -- against a
# stub `kubectl` whose state lives in files.
#
#   tools/release/test_rollout_smoke.sh     (exit 0 = all cases pass)
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
S=$T/state
mkdir -p "$S" "$T/bin"

cat >"$T/bin/kubectl" <<'EOF'
#!/usr/bin/env bash
# Stub. State: $S/rev $S/img $S/gen $S/rv (resourceVersion, bumped by every
# write), $S/rst (the template's restartedAt, "-" if never restarted), $S/revs
# ("rev image restartedAt" per revision; the ReplicaSets are one per pod
# TEMPLATE, so a restart of the same image is a ReplicaSet of its own, each
# carrying the latest revision that used it, as the controller does).
# A write that changes the template is recorded under its --field-manager in
# the response's managedFields, and only if --show-managed-fields asks for it.
# Scenario: $S/status (one verdict per `rollout status` call: ok, timeout,
# connerr; empty = ok), $S/getfail (number of failing `get`s, or always),
# $S/undo (ok, fail, wrongimage: what the guarded patch does), $S/race
# (someone restarts the deployment just before the patch lands),
# $S/statusrace (for that many patches, a status-only update -- the
# resourceVersion moves, nothing else -- lands just before), $S/rsgone /
# $S/rsbad (revisions whose ReplicaSet is gone / runs another image),
# $S/rsfail (listing ReplicaSets fails), $S/smoke (what /version answers).
# Every guarded patch logs the resourceVersion it carried to $S/precond.
S=$STUB_STATE
args=()
while [ $# -gt 0 ]; do
  case "$1" in --context|-n) shift 2 ;; *) args+=("$1"); shift ;; esac
done
echo "${args[*]}" >>"$S/calls"
bump() { echo $(( $(cat "$S/rv") + 1 )) >"$S/rv"; }
# newtpl <image> <restartedAt>: a write that changes the pod template.
newtpl() {
  local n=$(( $(cat "$S/rev") + 1 ))
  echo "$n" >"$S/rev"; echo "$1" >"$S/img"; echo "$2" >"$S/rst"; echo "$n $1 $2" >>"$S/revs"
  echo $(( $(cat "$S/gen") + 1 )) >"$S/gen"; bump
}
# respond <changed: true|false>: the Deployment as the API answers our write.
respond() {
  python3 - "$S" "$1" "${args[@]}" <<'PY1'
import json, os, sys
S, changed, args = sys.argv[1], sys.argv[2] == "true", sys.argv[3:]
md = {"name": "server", "generation": int(open(os.path.join(S, "gen")).read())}
mf = [{"manager": "kubectl-rollout", "operation": "Update", "fieldsV1": {"f:spec": {"f:template": {}}}}]
who = [a.split("=", 1)[1] for a in args if a.startswith("--field-manager=")] or ["kubectl-client-side-apply"]
if changed:
    mf.append({"manager": who[0], "operation": "Update", "fieldsV1": {"f:spec": {"f:template": {"f:spec": {}}}}})
elif os.path.exists(os.path.join(S, "speconly")):
    mf.append({"manager": who[0], "operation": "Update", "fieldsV1": {"f:spec": {"f:replicas": {}}}})
if "--show-managed-fields" in args:
    md["managedFields"] = mf
print(json.dumps({"kind": "Deployment", "metadata": md}))
PY1
}
pop() { local f=$S/$1 v; v=$(head -1 "$f" 2>/dev/null); [ -f "$f" ] && sed -i 1d "$f"; echo "${v:-$2}"; }
case "${args[0]} ${args[1]}" in
  "get deploy/"*)
    if [ "${args[3]:-}" = json ]; then
      g=$(cat "$S/getfail" 2>/dev/null || echo 0)
      if [ "$g" = always ]; then echo "The connection to the server was refused" >&2; exit 1; fi
      if [ "$g" -gt 0 ]; then echo $((g - 1)) >"$S/getfail"; echo "The connection to the server was refused" >&2; exit 1; fi
      printf '{"kind":"Deployment","metadata":{"name":"server","uid":"uid-server","resourceVersion":"%s","generation":%s,"annotations":{"deployment.kubernetes.io/revision":"%s"}},"spec":{"replicas":1,"template":{"metadata":{"labels":{"app.kubernetes.io/name":"server"},"annotations":{"restartedAt":"%s"}},"spec":{"containers":[{"name":"server","image":"%s"}]}}},"status":{"observedGeneration":%s}}\n' \
        "$(cat "$S/rv")" "$(cat "$S/gen")" "$(cat "$S/rev")" "$(cat "$S/rst")" "$(cat "$S/img")" "$(cat "$S/gen")"
      exit 0
    fi
    g=$(cat "$S/getfail" 2>/dev/null || echo 0)
    if [ "$g" = always ]; then echo "The connection to the server was refused" >&2; exit 1; fi
    if [ "$g" -gt 0 ]; then echo $((g - 1)) >"$S/getfail"; echo "The connection to the server was refused" >&2; exit 1; fi
    if [[ "${args[*]}" == *"{.metadata.resourceVersion}"* ]]; then
      cat "$S/rv"
    elif [[ "${args[*]}" == *observedGeneration* ]]; then
      # The controller lags an apply: for $S/lag reads the annotation still
      # shows the previous revision and observedGeneration < generation.
      l=$(cat "$S/lag" 2>/dev/null || echo 0)
      if [ "$l" -gt 0 ]; then
        echo $((l - 1)) >"$S/lag"
        printf '%s\t%s\t%s\t%s' "$(( $(cat "$S/rev") - 1 ))" "$(cat "$S/gen")" "$(( $(cat "$S/gen") - 1 ))" "$(cat "$S/img")"
      elif w=$(cat "$S/oldpod" 2>/dev/null || echo 0); [ "$w" -gt 0 ]; then
        # Recreate: for $S/oldpod reads the old pod is still stopping. The
        # new spec is observed, but the new revision does not exist yet.
        echo $((w - 1)) >"$S/oldpod"
        printf '%s\t%s\t%s\t%s' "$(( $(cat "$S/rev") - 1 ))" "$(cat "$S/gen")" "$(cat "$S/gen")" "$(cat "$S/img")"
      else
        printf '%s\t%s\t%s\t%s' "$(cat "$S/rev")" "$(cat "$S/gen")" "$(cat "$S/gen")" "$(cat "$S/img")"
      fi
    else
      printf '%s\t%s\t%s' "$(cat "$S/rev")" "$(cat "$S/gen")" "$(cat "$S/img")"
    fi ;;
  "rollout status")
    case "$(pop status ok)" in
      ok) echo "deployment \"x\" successfully rolled out" ;;
      timeout) echo "error: timed out waiting for the condition" >&2; exit 1 ;;
      connerr) echo "The connection to the server localhost:6443 was refused" >&2; exit 1 ;;
    esac ;;
  "get rs")
    if [ "${args[3]:-}" != json ]; then echo "(stub get rs)"; exit 0; fi
    [ -f "$S/rsfail" ] && { echo "The connection to the server was refused" >&2; exit 1; }
    python3 - "$S" <<'PY2'
import json, os, sys
S = sys.argv[1]
rd = lambda f: open(os.path.join(S, f)).read().split() if os.path.exists(os.path.join(S, f)) else []
latest = {}
for line in open(os.path.join(S, "revs")):
    rev, img, rst = line.split()
    latest[img, rst] = rev
items = []
for (img, rst), rev in latest.items():
    if rev in rd("rsgone"):
        continue
    if rev in rd("rsbad"):
        img = "x/other:zzz"
    items.append({"kind": "ReplicaSet", "metadata": {"name": f"server-h{rev}", "annotations": {"deployment.kubernetes.io/revision": rev},
                  "ownerReferences": [{"kind": "Deployment", "name": "server", "uid": "uid-server"}]},
                  "spec": {"template": {"metadata": {"labels": {"app.kubernetes.io/name": "server", "pod-template-hash": f"h{rev}"}, "annotations": {"restartedAt": rst}},
                                        "spec": {"containers": [{"name": "server", "image": img}]}}}})
# someone else's ReplicaSet with the same revision number: never chosen
items.append({"kind": "ReplicaSet", "metadata": {"name": "other-1", "annotations": {"deployment.kubernetes.io/revision": "1"},
              "ownerReferences": [{"kind": "Deployment", "name": "other", "uid": "uid-other"}]},
              "spec": {"template": {"metadata": {"labels": {}}, "spec": {"containers": [{"name": "x", "image": "x/other:zzz"}]}}}})
print(json.dumps({"kind": "List", "items": items}))
PY2
    ;;
  "patch deploy/"*)
    # The guarded undo: a JSON patch that sets metadata.resourceVersion (the
    # precondition) and replaces /spec/template. Refused with 409 Conflict
    # if the object changed since that resourceVersion, as the API does.
    pf=""; for ((i = 2; i < ${#args[@]}; i++)); do [ "${args[i]}" = --patch-file ] && pf=${args[i+1]}; done
    read -r prv pimg hashlabel prst < <(python3 -c '
import json, sys
p = json.load(open(sys.argv[1]))
rv = [o["value"] for o in p if o["path"] == "/metadata/resourceVersion"]
t = [o["value"] for o in p if o["path"] == "/spec/template"][0]
print(rv[0] if rv else "-", t["spec"]["containers"][0]["image"], "pod-template-hash" in t["metadata"].get("labels", {}), t["metadata"]["annotations"]["restartedAt"])' "$pf")
    echo "$prv $hashlabel" >>"$S/precond"
    if [ -f "$S/race" ]; then
      rm -f "$S/race"; newtpl "$(cat "$S/img")" race
    fi
    sr=$(cat "$S/statusrace" 2>/dev/null || echo 0)
    if [ "$sr" -gt 0 ]; then echo $((sr - 1)) >"$S/statusrace"; bump; fi
    mode=$(cat "$S/undo" 2>/dev/null || echo ok)
    [ "$mode" = fail ] && { echo "Error from server (InternalError): etcdserver: request timed out" >&2; exit 1; }
    if [ "$prv" != "$(cat "$S/rv")" ]; then
      echo 'Error from server (Conflict): Operation cannot be fulfilled on deployments.apps "server": the object has been modified; please apply your changes to the latest version and try again' >&2; exit 1
    fi
    [ "$mode" = wrongimage ] && pimg=someone/else:zzz
    newtpl "$pimg" "$prst"
    echo "deployment.apps/server patched" ;;
  "set image")
    # set image deploy/x c=IMG -o json: the API's response is the patched
    # Deployment; NOTHING when the image is already set (as real kubectl).
    want=${args[3]#*=}
    [ "$want" = "$(cat "$S/img")" ] && exit 0
    newtpl "$want" "$(cat "$S/rst")"
    if [ -f "$S/garbage" ]; then echo "not json"; else respond true; fi ;;
  "apply -k")
    # apply -k DIR -o json: a List of every object with its stored
    # generation; changes the image only if $S/applyimg says so, and only
    # the spec outside the template (a new generation, no revision) if
    # $S/speconly exists.
    changed=false
    if [ -f "$S/applyimg" ] && [ "$(cat "$S/applyimg")" != "$(cat "$S/img")" ]; then
      newtpl "$(cat "$S/applyimg")" "$(cat "$S/rst")"; changed=true
    elif [ -f "$S/speconly" ]; then
      echo $(( $(cat "$S/gen") + 1 )) >"$S/gen"; bump
    fi
    printf '{"kind":"List","items":[{"kind":"Service","metadata":{"name":"server"}},%s]}\n' "$(respond $changed)" ;;
  "rollout history"|"get pods") echo "(stub ${args[0]} ${args[1]})" ;;
  "run "*) cat "$S/smoke" 2>/dev/null ;;
  *) echo "stub: unexpected: ${args[*]}" >&2; exit 9 ;;
esac
EOF
chmod +x "$T/bin/kubectl"
export PATH="$T/bin:$PATH" STUB_STATE=$S READ_SLEEP=0 SETTLE_SLEEP=0 SETTLE_TRIES=5 GITHUB_ACTIONS=""

OLD=space-adventure/server:aaa0001
NEW=space-adventure/server:bbb0002
BL=$T/baseline.tsv
AP=$T/applied.tsv
RP=$T/response.tsv

# fresh <rev> <img> [<rev> <img>]...: the deployment's history; the last
# pair is current. Then baseline it at revision 1 unless told otherwise.
fresh() {
  rm -rf "$S" && mkdir -p "$S"; : >"$S/revs"; echo 3 >"$S/gen"; echo 100 >"$S/rv"; echo - >"$S/rst"; rm -f "$AP" "$RP"
  while [ $# -gt 0 ]; do echo "$1 $2 -" >>"$S/revs"; echo "$1" >"$S/rev"; echo "$2" >"$S/img"; shift 2; done
}
baseline_now() { "$HERE/baseline.sh" --out "$BL" server >/dev/null; }
AFTER=("$HERE/baseline.sh" --after-apply --baseline "$BL" --response "$RP" --out "$AP" server)
applied_now() { "${AFTER[@]}" >/dev/null; }
# This run's write, through apply.sh (the response carries its generation):
# set image to the candidate (rehearsal shape), or apply -k with nothing to
# change (production shape, server already on the build).
apply_only() { "$HERE/apply.sh" --response "$RP" --set-image server "server=$NEW" >/dev/null; }
noop_apply() { "$HERE/apply.sh" --response "$RP" --kustomize "$T/kdir" server >/dev/null; }
apply_new() { apply_only; applied_now; }
# Someone else, after our apply: a new revision with the same image
# (kubectl rollout restart), or a spec change without one (scale, pause).
bump_rv() { echo $(( $(cat "$S/rv") + 1 )) >"$S/rv"; }
restart_by_other() { local r=$(( $(cat "$S/rev") + 1 )); echo "$r" >"$S/rev"; echo "by-other-$r" >"$S/rst"; echo "$r $(cat "$S/img") by-other-$r" >>"$S/revs"; echo $(( $(cat "$S/gen") + 1 )) >"$S/gen"; bump_rv; }
scale_by_other() { echo $(( $(cat "$S/gen") + 1 )) >"$S/gen"; bump_rv; }
# The undo is the guarded patch; a bare `rollout undo` must never be issued.
undo_called() { grep -q '^patch deploy/' "$S/calls" 2>/dev/null; }
patches() { grep -c '^patch deploy/' "$S/calls" 2>/dev/null; }
raw_undo() { grep -q '^rollout undo' "$S/calls" 2>/dev/null; }

fails=0
check() { # name want-exit pattern [no-undo|undo] -- command...
  local name=$1 want=$2 pat=$3 u=$4 out rc; shift 5
  out=$("$@" 2>&1); rc=$?
  LAST_OUT=$out
  local ok=1
  [ "$rc" = "$want" ] || ok=0
  grep -q -- "$pat" <<<"$out" || ok=0
  case $u in
    no-undo) undo_called && ok=0 ;;
    undo) undo_called || ok=0 ;;
  esac
  raw_undo && ok=0
  if [ $ok = 1 ]; then echo "ok   $name"; else
    echo "FAIL $name (exit $rc, want $want)"; printf '     %s\n' "$out"; fails=$((fails + 1)); fi
}
ROLL=("$HERE/rollout.sh" --timeout 5s --baseline "$BL" --applied "$AP" --applied-image "server=$NEW" server)
SMOKE=("$HERE/smoke.sh" --expect bbb0002 --baseline "$BL" --applied "$AP" --applied-image "$NEW" --timeout 5s)

# --- baseline
fresh 1 "$OLD"; echo always >"$S/getfail"; rm -f "$BL"
check "baseline unreadable -> exit 1, nothing written (fails before apply)" 1 "cannot read deploy/server" any -- "$HERE/baseline.sh" --out "$BL" server
[ -e "$BL" ] && { echo "FAIL baseline file written despite failure"; fails=$((fails + 1)); }
fresh 1 "$OLD"; echo 1 >"$S/getfail"
check "baseline survives one transient read error" 0 "baseline deploy/server: revision 1" any -- "$HERE/baseline.sh" --out "$BL" server
check "rollout without --baseline -> usage" 2 "baseline" any -- "$HERE/rollout.sh" server

# --- happy paths
fresh 1 "$OLD"; baseline_now; apply_new
check "changed revision, rollout completes" 0 "rollout complete: server" no-undo -- "${ROLL[@]}"
echo bbb0002 >"$S/smoke"
check "changed revision, smoke passes" 0 "smoke passed" no-undo -- "${SMOKE[@]}"
fresh 1 "$NEW"; baseline_now; noop_apply; applied_now; echo bbb0002 >"$S/smoke"
check "no-op rollout (server already on the build), smoke passes" 0 "smoke passed" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; printf 'connerr\nok\n' >"$S/status"
check "transient status error, then complete -> pass, no undo" 0 "rollout complete" no-undo -- "${ROLL[@]}"

# --- changed revision: explicit undo to the baseline, verified
fresh 1 "$OLD"; baseline_now; apply_new; printf 'timeout\nok\n' >"$S/status"; DECIDED_RV=$(cat "$S/rv")
check "changed revision + rollout timeout -> undo to baseline, verified (exit 1)" 1 "rolled back deploy/server: verified on the baseline image $OLD" undo -- "${ROLL[@]}"
if [ "$(patches)" = 1 ] && [ "$(cat "$S/precond")" = "$DECIDED_RV False" ] && [ "$(cat "$S/img")" = "$OLD" ] \
   && grep -q "ReplicaSet server-h1, image $OLD), only if it is still at resourceVersion $DECIDED_RV" <<<"$LAST_OUT"; then
  echo "ok   ... ONE guarded patch, carrying the decision read's resourceVersion $DECIDED_RV, revision 1's template without pod-template-hash; no rollout undo; runs $OLD"
else echo "FAIL undo target/state (patches $(patches), precondition '$(cat "$S/precond" 2>/dev/null)', want '$DECIDED_RV False')"; fails=$((fails + 1)); fi
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"
check "changed revision + smoke mismatch -> undo to baseline, verified (exit 1)" 1 "rolled back deploy/server: verified" undo -- "${SMOKE[@]}"
fresh 1 "$OLD" 2 "$NEW" 3 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"
check "baseline revision 3 (itself an earlier undo) -> revision 3's template restored, verified by image" 1 "baseline revision 3, now revision 5" undo -- "${SMOKE[@]}"

# --- no undo
fresh 1 "$NEW"; baseline_now; noop_apply; applied_now; echo wrong0 >"$S/smoke"
check "no-op (revision unchanged) + smoke mismatch -> NO undo (exit 4)" 4 "no undo: this run did not change deploy/server" no-undo -- "${SMOKE[@]}"
fresh 1 "$NEW"; baseline_now; noop_apply; applied_now; echo timeout >"$S/status"
check "no-op + rollout status timeout -> NO undo (exit 4)" 4 "no undo: this run did not change" no-undo -- "${ROLL[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; printf 'connerr\nconnerr\nconnerr\n' >"$S/status"
check "status unavailable (connection errors) -> NO undo (exit 4)" 4 "no undo: the rollout status of deploy/server could not be read" no-undo -- "${ROLL[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; echo 2 >"$S/rev"; echo other/hotfix:ccc >"$S/img"; echo wrong0 >"$S/smoke"
check "ownership not confirmed (someone else's image) + smoke mismatch -> NO undo" 4 "cannot confirm deploy/server is this run's change" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; echo always >"$S/getfail"
check "state unreadable when deciding -> NO undo" 4 "no undo: cannot read deploy/server now" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; : >"$S/smoke"
check "smoke cannot get an answer -> NO undo (exit 4)" 4 "no undo: /version of server could not be read" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; echo timeout >"$S/status"
check "deployment without --applied-image -> NO undo" 4 "no applied image given for deploy/server" no-undo -- "$HERE/rollout.sh" --timeout 5s --baseline "$BL" --applied "$AP" server
check "rollout without --applied -> usage" 2 "applied" any -- "$HERE/rollout.sh" --baseline "$BL" server

# --- third review of #158: the deployment moved on after our apply
fresh 1 "$OLD"; baseline_now; apply_new; restart_by_other; echo wrong0 >"$S/smoke"
check "baseline rev 1, applied rev 2, then someone's rev 3 with the SAME image -> NO undo (exit 4)" 4 "has moved on since this run's apply (applied: revision 2, generation 4; now: revision 3, generation 5)" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; restart_by_other; echo timeout >"$S/status"
check "same, on a rollout timeout -> NO undo (exit 4)" 4 "has moved on" no-undo -- "${ROLL[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; scale_by_other; echo wrong0 >"$S/smoke"
check "same revision, higher generation (scale/pause by someone) -> NO undo" 4 "applied: revision 2, generation 4; now: revision 2, generation 5" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_only; echo wrong0 >"$S/smoke"
check "applied record missing -> NO undo (ownership cannot be established)" 4 "ownership cannot be established" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_only; echo always >"$S/getfail"
check "applied record unreadable -> warning, exit 0, no file (run continues)" 0 "no applied record" any -- "${AFTER[@]}"
[ -e "$AP" ] && { echo "FAIL applied file written despite unreadable state"; fails=$((fails + 1)); }
echo 0 >"$S/getfail"; echo wrong0 >"$S/smoke"
check "... then a smoke mismatch -> NO undo" 4 "ownership cannot be established" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_only; echo 3 >"$S/lag"
check "revision annotation lags the apply, then appears -> applied record is revision 2" 0 "applied deploy/server: revision 2, generation 4" any -- "${AFTER[@]}"
echo wrong0 >"$S/smoke"
check "... and that record lets the undo proceed (verified)" 1 "rolled back deploy/server: verified" undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_only; echo 3 >"$S/oldpod"
check "Recreate: old pod still stopping (spec observed, old revision) -> waits, applied record is revision 2" 0 "applied deploy/server: revision 2, generation 4" any -- "${AFTER[@]}"
printf 'timeout\nok\n' >"$S/status"
check "... and a failed rollout is undone (exit 1)" 1 "rolled back deploy/server: verified on the baseline image $OLD" undo -- "${ROLL[@]}"
fresh 1 "$OLD"; baseline_now; apply_only; echo 99 >"$S/oldpod"
check "Recreate: old pod never stops -> no applied record" 0 "is the old pod still stopping" any -- "${AFTER[@]}"
fresh 1 "$OLD"; baseline_now; apply_only; echo 99 >"$S/lag"
check "controller never catches up within the bound -> no applied record" 0 "did not settle" any -- "${AFTER[@]}"

# --- fourth review of #158: ownership comes from OUR write's response
fresh 1 "$OLD"; baseline_now; apply_only; restart_by_other; applied_now; echo wrong0 >"$S/smoke"
[ -e "$AP" ] && [ -s "$AP" ] && { echo "FAIL a restart before the record still produced a record"; fails=$((fails + 1)); }
check "(1) changed server, a restart BEFORE the applied record -> NO undo (exit 4)" 4 "ownership cannot be established" no-undo -- "${SMOKE[@]}"
fresh 1 "$NEW"; baseline_now; noop_apply; restart_by_other; applied_now; echo wrong0 >"$S/smoke"
check "(2) unchanged server (response gen == baseline), a restart before the record -> NO undo" 4 "ownership cannot be established" no-undo -- "${SMOKE[@]}"
fresh 1 "$NEW"; baseline_now; noop_apply; restart_by_other
check "... the record step says why (someone wrote after us)" 0 "generation is 4 but our write returned 3: someone wrote after us" any -- "${AFTER[@]}"
fresh 1 "$OLD"; baseline_now; restart_by_other; apply_only; echo wrong0 >"$S/smoke"
check "a restart between the baseline and our write (response = baseline + 2) -> no record" 0 "another write landed between the baseline and ours" any -- "${AFTER[@]}"
check "... then a smoke mismatch -> NO undo" 4 "ownership cannot be established" no-undo -- "${SMOKE[@]}"
# #159: the generation alone cannot tell our write from somebody's restart
# when ours changed nothing. Both ReplicaSets exist, with the same image.
fresh 1 "$NEW"; baseline_now; restart_by_other; noop_apply; applied_now; echo wrong0 >"$S/smoke"
check "(3) a restart between the baseline and an UNCHANGED write (response = baseline + 1) -> NO undo" 4 "ownership cannot be established" no-undo -- "${SMOKE[@]}"
check "... the record step says why (our write did not change the template)" 0 "our write did not change the pod template" any -- "${AFTER[@]}"
fresh 1 "$NEW"; baseline_now; restart_by_other; noop_apply; applied_now; echo timeout >"$S/status"
check "... nor when the rollout fails" 4 "ownership cannot be established" no-undo -- "${ROLL[@]}"
fresh 1 "$NEW"; baseline_now; touch "$S/speconly"; noop_apply
check "our write changed the spec but not the template -> no record" 0 "our write did not change the pod template" any -- "${AFTER[@]}"
fresh 1 "$OLD"; baseline_now; apply_only; awk -F'\t' -v OFS='\t' '{ print $1, $2 }' "$RP" >"$RP.old" && mv "$RP.old" "$RP"
check "a response without the template evidence -> no record" 0 "our write did not change the pod template" any -- "${AFTER[@]}"
fresh 1 "$OLD" 2 "$NEW"; baseline_now; echo "$OLD" >"$S/applyimg"; noop_apply; applied_now
grep -qP '^server\t3\t' "$AP" || { echo "FAIL an apply -k that changed the image got no applied record"; fails=$((fails + 1)); }
fresh 1 "$NEW"; baseline_now; "$HERE/apply.sh" --response "$RP" --set-image server "server=$NEW" >/dev/null
check "set image to the image it already has: empty response -> no generation, no record" 0 "the write's response carried no generation" any -- "${AFTER[@]}"
fresh 1 "$OLD"; baseline_now; touch "$S/garbage"
check "unparseable response -> warning, no generation line" 0 "not JSON" any -- "$HERE/apply.sh" --response "$RP" --set-image server "server=$NEW"
[ -s "$RP" ] && { echo "FAIL response file has a line despite garbage"; fails=$((fails + 1)); }
applied_now; echo wrong0 >"$S/smoke"
check "... then a smoke mismatch -> NO undo" 4 "ownership cannot be established" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; echo "$NEW" >"$S/applyimg"
check "apply -k response: generation extracted for the Deployment" 0 "response: deploy/server generation 4" any -- "$HERE/apply.sh" --response "$RP" --kustomize "$T/kdir" server
check "... record accepted (generation matches the response)" 0 "applied deploy/server: revision 2, generation 4 (= our write's response; baseline generation 3)" any -- "${AFTER[@]}"
echo wrong0 >"$S/smoke"
check "... and the normal undo still works (verified)" 1 "rolled back deploy/server: verified on the baseline image $OLD" undo -- "${SMOKE[@]}"
check "apply.sh without a mode -> usage" 2 "usage" any -- "$HERE/apply.sh" --response "$RP" server

# --- incomplete recovery is reported as such, never as "rolled back"
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; echo timeout >"$S/status"
check "undo succeeds but its wait times out -> INCOMPLETE (exit 3)" 3 "recovery INCOMPLETE" undo -- "${SMOKE[@]}"
if grep -q "rolled back deploy" <<<"$LAST_OUT"; then echo "FAIL INCOMPLETE case printed rolled back"; fails=$((fails + 1)); else echo "ok   ... and it did not print \"rolled back\""; fi
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; echo wrongimage >"$S/undo"
check "undo completes but image is not the baseline's -> INCOMPLETE (exit 3)" 3 "after the undo deploy/server runs 'someone/else:zzz'" undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; printf 'timeout\n' >"$S/status"; echo fail >"$S/undo"
check "guarded write fails for another reason (object unchanged) -> INCOMPLETE (exit 3)" 3 "recovery INCOMPLETE: the guarded undo of deploy/server to revision 1 failed" undo -- "${ROLL[@]}"

# --- fifth review of #158: the undo is one write, preconditioned on the decision read
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; touch "$S/race"
check "a write lands between the decision read and the guarded patch -> Conflict -> NO undo (exit 4)" 4 "no undo: deploy/server changed while undoing (resourceVersion 101 at the refused write's decision, now revision 3, generation 5" undo -- "${SMOKE[@]}"
if [ "$(patches)" = 1 ] && [ "$(cat "$S/img")" = "$NEW" ] && [ "$(cat "$S/rev")" = 3 ] && grep -q "(Conflict)" <<<"$LAST_OUT"; then
  echo "ok   ... exactly one write (refused); the re-decision saw the spec moved, no second write; the injected restart (revision 3, $NEW) is intact"
else echo "FAIL conflict: patches $(patches), state rev $(cat "$S/rev") $(cat "$S/img")"; fails=$((fails + 1)); fi
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; echo 1 >"$S/statusrace"; DECIDED_RV=$(cat "$S/rv")
check "a status-only update refuses the first guarded write -> re-decision -> second write succeeds, verified (exit 1)" 1 "rolled back deploy/server: verified on the baseline image $OLD" undo -- "${SMOKE[@]}"
if [ "$(patches)" = 2 ] && [ "$(head -1 "$S/precond")" = "$DECIDED_RV False" ] && [ "$(sed -n 2p "$S/precond")" = "$((DECIDED_RV + 1)) False" ] \
   && grep -q "re-deciding on a fresh read" <<<"$LAST_OUT" && grep -q "only if it is still at resourceVersion $((DECIDED_RV + 1)) (attempt 2/3)" <<<"$LAST_OUT"; then
  echo "ok   ... two writes: the first carried resourceVersion $DECIDED_RV, the second the NEW $((DECIDED_RV + 1)); runs $(cat "$S/img")"
else echo "FAIL re-decision: patches $(patches), preconditions '$(tr '\n' ',' <"$S/precond")'"; fails=$((fails + 1)); fi
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; echo 3 >"$S/statusrace"
check "status-only updates refuse all 3 guarded writes -> NO undo (exit 4)" 4 "could not write on a stable object — deploy/server changed under each of 3 guarded writes" undo -- "${SMOKE[@]}"
if [ "$(patches)" = 3 ] && [ "$(cat "$S/img")" = "$NEW" ]; then echo "ok   ... exactly 3 writes, all refused; nothing reverted"
else echo "FAIL 3 conflicts: patches $(patches), image $(cat "$S/img")"; fails=$((fails + 1)); fi
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; echo 1 >"$S/rsgone"
check "baseline ReplicaSet gone (history limit) -> NO undo (exit 4), no write" 4 "the ReplicaSet of deploy/server's baseline revision 1 no longer exists" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; echo 1 >"$S/rsbad"
check "baseline ReplicaSet runs another image -> NO undo (exit 4), no write" 4 "ReplicaSet server-h1 (revision 1 of deploy/server) runs 'x/other:zzz', not the baseline's" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; touch "$S/rsfail"
check "ReplicaSets cannot be listed -> NO undo (exit 4), no write" 4 "cannot list the ReplicaSets of deploy/server" no-undo -- "${SMOKE[@]}"
# Static: no bare `rollout undo` anywhere in the undo path (comments aside).
# shellcheck disable=SC2016 # the literal source text is what is searched for
GUARDED='k patch "deploy/$d" --type=json --patch-file "$UNDO_DIR/patch.json"'
if grep -nE '^[^#]*rollout[[:space:]]+undo' "$HERE/lib-deploy.sh" "$HERE/rollout.sh" "$HERE/smoke.sh"; then
  echo "FAIL a bare rollout undo is in the release scripts' undo path"; fails=$((fails + 1))
elif ! grep -qF "$GUARDED" "$HERE/lib-deploy.sh"; then
  echo "FAIL the guarded patch is not in lib-deploy.sh"; fails=$((fails + 1))
else echo "ok   no bare rollout undo in lib-deploy.sh / rollout.sh / smoke.sh; the undo is the guarded patch"; fi

if [ $fails -ne 0 ]; then echo "rollout/smoke: $fails case(s) failed"; exit 1; fi
echo "rollout/smoke: all cases pass"
