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
# Stub. State: $S/rev $S/img $S/gen, $S/revs ("rev image" per revision).
# Scenario: $S/status (one verdict per `rollout status` call: ok, timeout,
# connerr; empty = ok), $S/getfail (number of failing `get`s, or always),
# $S/undo (ok, fail, wrongimage), $S/smoke (what /version answers).
S=$STUB_STATE
args=()
while [ $# -gt 0 ]; do
  case "$1" in --context|-n) shift 2 ;; *) args+=("$1"); shift ;; esac
done
echo "${args[*]}" >>"$S/calls"
pop() { local f=$S/$1 v; v=$(head -1 "$f" 2>/dev/null); [ -f "$f" ] && sed -i 1d "$f"; echo "${v:-$2}"; }
case "${args[0]} ${args[1]}" in
  "get deploy/"*)
    g=$(cat "$S/getfail" 2>/dev/null || echo 0)
    if [ "$g" = always ]; then echo "The connection to the server was refused" >&2; exit 1; fi
    if [ "$g" -gt 0 ]; then echo $((g - 1)) >"$S/getfail"; echo "The connection to the server was refused" >&2; exit 1; fi
    if [[ "${args[*]}" == *observedGeneration* ]]; then
      # The controller lags an apply: for $S/lag reads the annotation still
      # shows the previous revision and observedGeneration < generation.
      l=$(cat "$S/lag" 2>/dev/null || echo 0)
      if [ "$l" -gt 0 ]; then
        echo $((l - 1)) >"$S/lag"
        printf '%s\t%s\t%s\t%s' "$(( $(cat "$S/rev") - 1 ))" "$(cat "$S/gen")" "$(( $(cat "$S/gen") - 1 ))" "$(cat "$S/img")"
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
  "rollout undo")
    to=${args[3]#--to-revision=}
    mode=$(cat "$S/undo" 2>/dev/null || echo ok)
    [ "$mode" = fail ] && { echo "error: unable to find specified revision" >&2; exit 1; }
    img=$(awk -v r="$to" '$1 == r { print $2 }' "$S/revs")
    [ "$mode" = wrongimage ] && img=someone/else:zzz
    new=$(( $(cat "$S/rev") + 1 ))
    echo "$new" >"$S/rev"; echo "$img" >"$S/img"; echo "$new $img" >>"$S/revs"
    echo $(( $(cat "$S/gen") + 1 )) >"$S/gen"
    echo "deployment.apps/x rolled back" ;;
  "rollout history"|"get rs"|"get pods") echo "(stub ${args[0]} ${args[1]})" ;;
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

# fresh <rev> <img> [<rev> <img>]...: the deployment's history; the last
# pair is current. Then baseline it at revision 1 unless told otherwise.
fresh() {
  rm -rf "$S" && mkdir -p "$S"; : >"$S/revs"; echo 3 >"$S/gen"; rm -f "$AP"
  while [ $# -gt 0 ]; do echo "$1 $2" >>"$S/revs"; echo "$1" >"$S/rev"; echo "$2" >"$S/img"; shift 2; done
}
baseline_now() { "$HERE/baseline.sh" --out "$BL" server >/dev/null; }
applied_now() { "$HERE/baseline.sh" --after-apply --out "$AP" server >/dev/null; }
# This run's apply: a new revision and generation with the candidate image,
# then the applied record (unless told not to).
apply_only() { local r=$(( $(cat "$S/rev") + 1 )); echo "$r" >"$S/rev"; echo "$NEW" >"$S/img"; echo "$r $NEW" >>"$S/revs"; echo $(( $(cat "$S/gen") + 1 )) >"$S/gen"; }
apply_new() { apply_only; applied_now; }
# Someone else, after our apply: a new revision with the same image
# (kubectl rollout restart), or a spec change without one (scale, pause).
restart_by_other() { local r=$(( $(cat "$S/rev") + 1 )); echo "$r" >"$S/rev"; echo "$r $(cat "$S/img")" >>"$S/revs"; echo $(( $(cat "$S/gen") + 1 )) >"$S/gen"; }
scale_by_other() { echo $(( $(cat "$S/gen") + 1 )) >"$S/gen"; }
undo_called() { grep -q '^rollout undo' "$S/calls" 2>/dev/null; }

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
fresh 1 "$NEW"; baseline_now; applied_now; echo bbb0002 >"$S/smoke"
check "no-op rollout (server already on the build), smoke passes" 0 "smoke passed" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; printf 'connerr\nok\n' >"$S/status"
check "transient status error, then complete -> pass, no undo" 0 "rollout complete" no-undo -- "${ROLL[@]}"

# --- changed revision: explicit undo to the baseline, verified
fresh 1 "$OLD"; baseline_now; apply_new; printf 'timeout\nok\n' >"$S/status"
check "changed revision + rollout timeout -> undo to baseline, verified (exit 1)" 1 "rolled back deploy/server: verified on the baseline image $OLD" undo -- "${ROLL[@]}"
if grep -q "rollout undo deploy/server --to-revision=1" "$S/calls" && [ "$(cat "$S/img")" = "$OLD" ]; then
  echo "ok   ... it was --to-revision=1 and the deployment runs $OLD"
else echo "FAIL undo target/state"; fails=$((fails + 1)); fi
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"
check "changed revision + smoke mismatch -> undo to baseline, verified (exit 1)" 1 "rolled back deploy/server: verified" undo -- "${SMOKE[@]}"
fresh 1 "$OLD" 2 "$NEW" 3 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"
check "baseline revision 3 (itself an earlier undo) -> --to-revision=3, verified by image" 1 "baseline revision 3, now revision 5" undo -- "${SMOKE[@]}"

# --- no undo
fresh 1 "$NEW"; baseline_now; applied_now; echo wrong0 >"$S/smoke"
check "no-op (revision unchanged) + smoke mismatch -> NO undo (exit 4)" 4 "no undo: this run did not change deploy/server" no-undo -- "${SMOKE[@]}"
fresh 1 "$NEW"; baseline_now; applied_now; echo timeout >"$S/status"
check "no-op + rollout status timeout -> NO undo (exit 4)" 4 "no undo: this run did not change" no-undo -- "${ROLL[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; printf 'connerr\nconnerr\nconnerr\n' >"$S/status"
check "status unavailable (connection errors) -> NO undo (exit 4)" 4 "no undo: the rollout status of deploy/server could not be read" no-undo -- "${ROLL[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; echo 2 >"$S/rev"; echo other/hotfix:ccc >"$S/img"; echo wrong0 >"$S/smoke"
check "ownership not confirmed (someone else's image) + smoke mismatch -> NO undo" 4 "cannot confirm deploy/server is this run's change" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; echo always >"$S/getfail"
check "state unreadable when deciding -> NO undo" 4 "no undo: cannot read deploy/server now" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; : >"$S/smoke"
check "smoke cannot get an answer -> NO undo (exit 4)" 4 "no undo: /version could not be read" no-undo -- "${SMOKE[@]}"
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
check "applied record unreadable -> warning, exit 0, no file (run continues)" 0 "no applied record" any -- "$HERE/baseline.sh" --after-apply --out "$AP" server
[ -e "$AP" ] && { echo "FAIL applied file written despite unreadable state"; fails=$((fails + 1)); }
echo 0 >"$S/getfail"; echo wrong0 >"$S/smoke"
check "... then a smoke mismatch -> NO undo" 4 "ownership cannot be established" no-undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_only; echo 3 >"$S/lag"
check "revision annotation lags the apply, then appears -> applied record is revision 2" 0 "applied deploy/server: revision 2, generation 4" any -- "$HERE/baseline.sh" --after-apply --out "$AP" server
echo wrong0 >"$S/smoke"
check "... and that record lets the undo proceed (verified)" 1 "rolled back deploy/server: verified" undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_only; echo 99 >"$S/lag"
check "controller never catches up within the bound -> no applied record" 0 "did not settle" any -- "$HERE/baseline.sh" --after-apply --out "$AP" server

# --- incomplete recovery is reported as such, never as "rolled back"
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; echo timeout >"$S/status"
check "undo succeeds but its wait times out -> INCOMPLETE (exit 3)" 3 "recovery INCOMPLETE" undo -- "${SMOKE[@]}"
if grep -q "rolled back deploy" <<<"$LAST_OUT"; then echo "FAIL INCOMPLETE case printed rolled back"; fails=$((fails + 1)); else echo "ok   ... and it did not print \"rolled back\""; fi
fresh 1 "$OLD"; baseline_now; apply_new; echo wrong0 >"$S/smoke"; echo wrongimage >"$S/undo"
check "undo completes but image is not the baseline's -> INCOMPLETE (exit 3)" 3 "after the undo deploy/server runs 'someone/else:zzz'" undo -- "${SMOKE[@]}"
fresh 1 "$OLD"; baseline_now; apply_new; printf 'timeout\n' >"$S/status"; echo fail >"$S/undo"
check "undo command itself fails -> INCOMPLETE (exit 3)" 3 "recovery INCOMPLETE: rollout undo of deploy/server to revision 1 failed" undo -- "${ROLL[@]}"

if [ $fails -ne 0 ]; then echo "rollout/smoke: $fails case(s) failed"; exit 1; fi
echo "rollout/smoke: all cases pass"
