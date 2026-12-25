# shellcheck shell=bash
# Shared by baseline.sh, rollout.sh and smoke.sh (#152, second review of
# #158). Sourced, not run.
#
# THE RULE: never undo a revision this dispatch did not create. Two
# records frame this run's change: the BASELINE (baseline.sh, before the
# apply) and the APPLIED record (baseline.sh --after-apply, right after the
# apply, once the controller has observed it). An automatic undo happens
# only when ALL hold:
#   1. the deployment's current state can be read (retried);
#   2. an applied record exists (else ownership cannot be established);
#   3. applied generation != baseline generation and applied revision !=
#      baseline revision (this run's write changed the template -- not a
#      no-op; the applied record exists only if the API server listed the
#      template among the fields OUR write changed, #159);
#   4. current revision == applied revision AND current generation ==
#      applied generation (the deployment has not moved on since: no
#      restart, scale, pause or template change by anyone else);
#   5. its image is the image this run applied.
# Nothing these scripts run before the undo changes generation or
# revision (rollout status and the smoke pod do not touch the Deployment).
#
# The undo is ONE guarded write (fifth review of #158), never a bare
# `kubectl rollout undo` (which takes no precondition, so a write landing
# between our decision and the undo would be reverted with ours):
#   - the decision above is made on ONE read of the Deployment object
#     (`get -o json`), which also gives its metadata.resourceVersion;
#   - the baseline revision's pod template is taken from the ReplicaSet
#     this Deployment owns (ownerReferences uid) whose
#     deployment.kubernetes.io/revision is the baseline revision, minus
#     the pod-template-hash label (as `rollout undo` does); it must carry
#     the baseline image, or no undo;
#   - it is written with a JSON patch that also SETS
#     metadata.resourceVersion to the decision read's value. A patch that
#     carries a resourceVersion is a precondition: the API server refuses
#     it with 409 Conflict ("the object has been modified") if the object
#     changed after the decision -- by anyone, in any way -- and does not
#     retry it (measured on kind, QA-STATUS; a JSON-patch `test` op is
#     enforced too, but answers 422 "invalid", which says less).
#   - on a refusal it never retries blindly: it RE-DECIDES on a fresh read
#     -- the full decision (readable, applied record, revision AND
#     generation still the applied record's, image ours, baseline
#     ReplicaSet present with the baseline image). If all of it still holds
#     (only status / resourceVersion moved, e.g. the controller updating a
#     failing rollout's status), the guarded write is issued again with the
#     NEW resourceVersion. If anything fails on a re-read: exit 4 "changed
#     while undoing", no further write. At most UNDO_ATTEMPTS (3) guarded
#     writes; all refused: exit 4 "could not write on a stable object".
# It is then waited on and VERIFIED by image (the restored template gets a
# new revision number, so numbers prove nothing).
#
# RELEASE_TEST_PAUSE_BEFORE_UNDO=<seconds>: TEST ONLY (the kind proof in
# QA-STATUS injects a write here). Sleeps between the decision read and the
# guarded write. Unset by default; the workflow never sets it
# (check-triggers.py refuses it in deploy.yml).
#
# A DEPLOYMENT THIS RUN MADE (baseline.sh --may-create: the hosts of the mesh)
# has the baseline "0 0 new". All of the above holds for it, and its undo is a
# delete with the same precondition, waited for until its pods are gone.
#
# SEVERAL AT ONCE: the hosts and the gateway are one game, so undo_all undoes
# every deployment this run changed, the hosts first and `server` last and only
# if every host is undone: in the first release with a mesh `server` goes back to
# the single host, which must not run beside a host.
#
# Exit codes of rollout.sh / smoke.sh:
#   0  passed
#   1  failed; this run's change was undone and the baseline is verified
#   2  usage
#   3  failed; an undo was attempted and recovery is INCOMPLETE
#      (RUNBOOK "Undo did not complete")
#   4  failed; NO undo was attempted (no-op rollout, state unreadable, or
#      the change is not this run's) (RUNBOOK "No undo was attempted")
# Any non-zero fails the job, so the release never runs.

CONTEXT=${CONTEXT:-}
NS=${NS:-space-adventure}
READ_TRIES=${READ_TRIES:-3}
READ_SLEEP=${READ_SLEEP:-3}

k() { if [ -n "$CONTEXT" ]; then kubectl --context "$CONTEXT" -n "$NS" "$@"; else kubectl -n "$NS" "$@"; fi; }

# read_state <deployment> -> "revision<TAB>generation<TAB>images" (images
# space-separated), retried; non-zero when it cannot be read.
read_state() {
  local d=$1 out i
  for ((i = 1; i <= READ_TRIES; i++)); do
    if out=$(k get "deploy/$d" -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}{"\t"}{.metadata.generation}{"\t"}{.spec.template.spec.containers[*].image}' 2>/dev/null) \
       && [[ $out =~ ^[0-9]+$'\t'[0-9]+$'\t'.+ ]]; then
      printf '%s\n' "$out"
      return 0
    fi
    [ "$i" -lt "$READ_TRIES" ] && sleep "$READ_SLEEP"
  done
  return 1
}

# read_settled_state <deployment>: like read_state, but only once the
# controller has observed the latest spec (status.observedGeneration >=
# metadata.generation) -- the revision annotation is written by the
# controller a moment AFTER an apply bumps the generation, so reading it
# earlier would record the previous revision. That is not enough for a
# `Recreate` deployment (#257): its controller observes the new spec at once
# but makes the new revision only when the old pod has gone, which takes the
# players' warning and the last saves. So the ReplicaSet of the revision must
# also carry the deployment's pod template. Bounded: SETTLE_TRIES x
# SETTLE_SLEEP, which must cover terminationGracePeriodSeconds (60).
SETTLE_TRIES=${SETTLE_TRIES:-90}
SETTLE_SLEEP=${SETTLE_SLEEP:-1}
read_settled_state() {
  local d=$1 out rev gen obs img i dir
  dir=$(mktemp -d)
  for ((i = 1; i <= SETTLE_TRIES; i++)); do
    if out=$(k get "deploy/$d" -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}{"\t"}{.metadata.generation}{"\t"}{.status.observedGeneration}{"\t"}{.spec.template.spec.containers[*].image}' 2>/dev/null); then
      IFS=$'\t' read -r rev gen obs img <<<"$out"
      if [[ $rev =~ ^[0-9]+$ && $gen =~ ^[0-9]+$ && $obs =~ ^[0-9]+$ ]] && [ "$obs" -ge "$gen" ] && [ -n "$img" ] &&
         k get "deploy/$d" -o json >"$dir/deploy.json" 2>/dev/null && k get rs -o json >"$dir/rs.json" 2>/dev/null &&
         revision_is_current "$dir/deploy.json" "$dir/rs.json" "$rev" "$gen"; then
        rm -rf "$dir"
        printf '%s\t%s\t%s\n' "$rev" "$gen" "$img"
        return 0
      fi
    fi
    [ "$i" -lt "$SETTLE_TRIES" ] && sleep "$SETTLE_SLEEP"
  done
  rm -rf "$dir"
  return 1
}

# revision_is_current <deployment-json> <replicasets-json> <revision>
# <generation>: the deployment is still at that generation, and its own
# ReplicaSet of that revision has exactly its pod template.
revision_is_current() {
  python3 - "$@" <<'PY'
import json, sys
dep, rsl = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
def template(o):
    t = o["spec"]["template"]
    (t.get("metadata") or {}).get("labels", {}).pop("pod-template-hash", None)
    return t
ok = str(dep["metadata"]["generation"]) == sys.argv[4] and any(
    template(r) == template(dep) for r in rsl.get("items", [])
    if any(o.get("uid") == dep["metadata"]["uid"] for o in r["metadata"].get("ownerReferences") or [])
    and (r["metadata"].get("annotations") or {}).get("deployment.kubernetes.io/revision") == sys.argv[3])
sys.exit(0 if ok else 1)
PY
}

# read_object <deployment> <json-file> -> "revision<TAB>generation<TAB>
# images<TAB>resourceVersion", from ONE `get -o json` (kept in <json-file>
# for the guarded write), retried; non-zero when it cannot be read.
read_object() {
  local d=$1 f=$2 out i
  for ((i = 1; i <= READ_TRIES; i++)); do
    if k get "deploy/$d" -o json >"$f" 2>/dev/null && out=$(python3 - "$f" <<'PY'
import json, re, sys
o = json.load(open(sys.argv[1]))
md = o.get("metadata") or {}
rev = (md.get("annotations") or {}).get("deployment.kubernetes.io/revision", "")
gen, rv = md.get("generation"), md.get("resourceVersion", "")
imgs = " ".join(c.get("image", "") for c in o["spec"]["template"]["spec"]["containers"])
if not (re.fullmatch(r"[0-9]+", rev) and isinstance(gen, int) and rv and md.get("uid") and imgs.strip()):
    sys.exit(1)
print(f"{rev}\t{gen}\t{imgs}\t{rv}")
PY
); then
      printf '%s\n' "$out"
      return 0
    fi
    [ "$i" -lt "$READ_TRIES" ] && sleep "$READ_SLEEP"
  done
  return 1
}

# not_there <deployment>: the API server says there is none. An unreadable
# cluster is not that.
not_there() {
  local out
  out=$(k get "deploy/$1" -o name 2>&1) && return 1
  [[ $out == *"(NotFound)"* ]]
}

# undo_patch <deployment-json> <replicasets-json> <baseline-revision>
# <baseline-images> <patch-out>: writes the guarded JSON patch (set
# resourceVersion = the decision read's, replace /spec/template with the
# baseline ReplicaSet's template). Prints the ReplicaSet's name. Exit 1: no ReplicaSet owned by
# this Deployment has the baseline revision (history limit); 2: it does,
# but its image is not the baseline's.
undo_patch() {
  python3 - "$@" <<'PY'
import copy, json, sys
dep, rsl = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
brev, bimgs, out = sys.argv[3], sys.argv[4], sys.argv[5]
uid = dep["metadata"]["uid"]
rs = [r for r in rsl.get("items", [])
      if any(o.get("uid") == uid for o in r["metadata"].get("ownerReferences") or [])
      and (r["metadata"].get("annotations") or {}).get("deployment.kubernetes.io/revision") == brev]
if len(rs) != 1:
    sys.exit(1)
tpl = copy.deepcopy(rs[0]["spec"]["template"])
(tpl.get("metadata") or {}).get("labels", {}).pop("pod-template-hash", None)
imgs = " ".join(c.get("image", "") for c in tpl["spec"]["containers"])
print(rs[0]["metadata"]["name"])
if imgs != bimgs:
    print(imgs)
    sys.exit(2)
json.dump([{"op": "replace", "path": "/metadata/resourceVersion", "value": dep["metadata"]["resourceVersion"]},
           {"op": "replace", "path": "/spec/template", "value": tpl}], open(out, "w"))
PY
}

# baseline_of <file> <deployment> -> "revision<TAB>generation<TAB>images"
baseline_of() {
  awk -F'\t' -v d="$2" '$1 == d { print $2 "\t" $3 "\t" $4; found = 1 } END { exit !found }' "$1"
}

diag() { # deployment
  echo "--- $1: revision history"
  k rollout history "deploy/$1" 2>&1 || true
  echo "--- $1: image per revision (ReplicaSets)"
  k get rs -l "app.kubernetes.io/name=$1" \
    -o custom-columns='REVISION:.metadata.annotations.deployment\.kubernetes\.io/revision,REPLICASET:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas,DESIRED:.spec.replicas' 2>&1 || true
  echo "--- $1: pods"
  k get pods -l "app.kubernetes.io/name=$1" \
    -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[0].image,PHASE:.status.phase,READY:.status.containerStatuses[0].ready,WAITING:.status.containerStatuses[0].state.waiting.reason,RESTARTS:.status.containerStatuses[0].restartCount' 2>&1 || true
}

# wait_rollout <deployment> <timeout>: 0 complete, 1 the rollout did not
# complete (timed out / progress deadline), 2 the status could not be read
# (API or connection errors, retried) -- 2 must never lead to an undo.
wait_rollout() {
  local d=$1 t=$2 out rc i
  for ((i = 1; i <= READ_TRIES; i++)); do
    out=$(k rollout status "deploy/$d" --timeout="$t" 2>&1); rc=$?
    printf '%s\n' "$out"
    [ $rc -eq 0 ] && return 0
    if grep -qiE 'timed out waiting for the condition|exceeded its progress deadline' <<<"$out"; then
      return 1
    fi
    echo "rollout status of deploy/$d errored without a verdict (attempt $i/$READ_TRIES)"
    [ "$i" -lt "$READ_TRIES" ] && sleep "$READ_SLEEP"
  done
  return 2
}

# decide <deployment> <applied-image> <json-file>: THE RULE's conditions
# 1-5 on ONE fresh read of the object (kept in <json-file>), then the
# baseline ReplicaSet's template written to $UNDO_DIR/patch.json. Uses the
# caller's b_*/a_* variables; sets c_rev c_gen c_images c_rv and rs.
# Prints the reason and returns 4 when there is to be no undo.
decide() {
  local d=$1 applied=$2 f=$3 cur rc
  if ! cur=$(read_object "$d" "$f"); then
    echo "::error::no undo: cannot read deploy/$d now (API unreachable?), so this run cannot confirm the change is its own"
    return 4
  fi
  IFS=$'\t' read -r c_rev c_gen c_images c_rv <<<"$cur"
  echo "current  deploy/$d: revision $c_rev, generation $c_gen, image $c_images (resourceVersion $c_rv)"
  if [ -z "$a_rev" ]; then
    echo "::error::no undo: ownership cannot be established — no applied record for deploy/$d (the state right after this run's apply was never captured)"
    return 4
  fi
  if [ "$a_gen" = "$b_gen" ] || [ "$a_rev" = "$b_rev" ]; then
    echo "::error::no undo: this run did not change deploy/$d (our write left generation $b_gen / revision $b_rev as they were; it was already serving before this run)"
    return 4
  fi
  if [ "$c_rev" != "$a_rev" ] || [ "$c_gen" != "$a_gen" ]; then
    echo "::error::no undo: deploy/$d has moved on since this run's apply (applied: revision $a_rev, generation $a_gen; now: revision $c_rev, generation $c_gen) — a restart, scale, pause or template change that is not this run's"
    return 4
  fi
  if [ -z "$applied" ]; then
    echo "::error::no undo: no applied image given for deploy/$d, so this run cannot confirm the change is its own"
    return 4
  fi
  if [[ " $c_images " != *" $applied "* ]]; then
    echo "::error::no undo: cannot confirm deploy/$d is this run's change (it runs '$c_images', this run applied '$applied'; someone else changed it)"
    return 4
  fi
  if [ "$b_images" = new ]; then
    rs=none
    python3 - "$f" "$UNDO_DIR/patch.json" <<'PY'
import json, sys
md = json.load(open(sys.argv[1]))["metadata"]
json.dump({"kind": "DeleteOptions", "apiVersion": "v1", "propagationPolicy": "Foreground",
           "preconditions": {"uid": md["uid"], "resourceVersion": md["resourceVersion"]}}, open(sys.argv[2], "w"))
PY
    return 0
  fi
  # The baseline revision's template, from the ReplicaSet this Deployment owns.
  if ! k get rs -o json >"$UNDO_DIR/rs.json" 2>/dev/null; then
    echo "::error::no undo: cannot list the ReplicaSets of deploy/$d, so the baseline revision $b_rev's template is unknown"
    return 4
  fi
  rs=$(undo_patch "$f" "$UNDO_DIR/rs.json" "$b_rev" "$b_images" "$UNDO_DIR/patch.json"); rc=$?
  if [ $rc -eq 1 ]; then
    echo "::error::no undo: the ReplicaSet of deploy/$d's baseline revision $b_rev no longer exists (revisionHistoryLimit?), so its template cannot be restored. Baseline image: $b_images"
    return 4
  elif [ $rc -ne 0 ]; then
    echo "::error::no undo: ReplicaSet ${rs%%$'\n'*} (revision $b_rev of deploy/$d) runs '${rs#*$'\n'}', not the baseline's '$b_images'"
    return 4
  fi
  return 0
}

UNDO_ATTEMPTS=${UNDO_ATTEMPTS:-3}

# guarded_undo <deployment> <baseline-file> <applied-file> <applied-image-or-empty> <timeout>
# Applies THE RULE above; returns the exit code the caller should exit with.
guarded_undo() {
  local d=$1 file=$2 afile=$3 applied=$4 t=$5 base app b_rev b_gen b_images a_rev a_gen c_rev c_gen c_images c_rv after a_images
  local rs out rc n_rv d_rev d_gen d_rv attempt UNDO_DIR
  if ! base=$(baseline_of "$file" "$d"); then
    echo "::error::no undo: no baseline recorded for deploy/$d"
    return 4
  fi
  IFS=$'\t' read -r b_rev b_gen b_images <<<"$base"
  echo "baseline deploy/$d: revision $b_rev, image $b_images"
  if [ -n "$afile" ] && [ -r "$afile" ] && app=$(baseline_of "$afile" "$d"); then
    IFS=$'\t' read -r a_rev a_gen _ <<<"$app"
    echo "applied  deploy/$d: revision $a_rev, generation $a_gen"
  else
    a_rev="" a_gen=""
    echo "applied  deploy/$d: <no record>"
  fi
  UNDO_DIR=$(mktemp -d)
  for ((attempt = 1; ; attempt++)); do
    # The decision read: every check, and the write's precondition, use
    # this one object. Attempts after the first are RE-decisions.
    if ! decide "$d" "$applied" "$UNDO_DIR/deploy.json"; then
      if [ "$attempt" -gt 1 ]; then
        echo "::error::no undo: deploy/$d changed while undoing (resourceVersion $d_rv at the refused write's decision, now revision $c_rev, generation $c_gen, image $c_images; decided on revision $d_rev, generation $d_gen). Nothing was reverted. See docs/RUNBOOK.md \"No undo was attempted\""
      fi
      diag "$d"; rm -rf "$UNDO_DIR"; return 4
    fi
    d_rev=$c_rev d_gen=$c_gen d_rv=$c_rv
    if [ -n "${RELEASE_TEST_PAUSE_BEFORE_UNDO:-}" ]; then
      echo "TEST ONLY (RELEASE_TEST_PAUSE_BEFORE_UNDO): pausing ${RELEASE_TEST_PAUSE_BEFORE_UNDO}s between the decision read and the guarded write"
      sleep "$RELEASE_TEST_PAUSE_BEFORE_UNDO"
    fi
    echo "undoing deploy/$d to baseline revision $b_rev (ReplicaSet $rs, image $b_images), only if it is still at resourceVersion $c_rv (attempt $attempt/$UNDO_ATTEMPTS)"
    if [ "$b_images" = new ]; then
      out=$(k delete --raw "/apis/apps/v1/namespaces/$NS/deployments/$d" -f "$UNDO_DIR/patch.json" 2>&1) && out="deploy/$d deleted"
    else
      out=$(k patch "deploy/$d" --type=json --patch-file "$UNDO_DIR/patch.json" 2>&1)
    fi; rc=$?
    if [ $rc -eq 0 ]; then
      printf '%s\n' "$out"
      break
    fi
    printf '%s\n' "$out"
    # Refused. Only a moved object (a precondition failure) is re-decided;
    # anything else is a failed undo.
    if ! n_rv=$(k get "deploy/$d" -o jsonpath='{.metadata.resourceVersion}' 2>/dev/null) || [ -z "$n_rv" ] || [ "$n_rv" = "$c_rv" ]; then
      echo "::error::recovery INCOMPLETE: the guarded undo of deploy/$d to revision $b_rev failed. Baseline: revision $b_rev, $b_images; current: revision $c_rev, $c_images. See docs/RUNBOOK.md \"Undo did not complete\""
      diag "$d"; rm -rf "$UNDO_DIR"; return 3
    fi
    if [ "$attempt" -ge "$UNDO_ATTEMPTS" ]; then
      echo "::error::no undo: could not write on a stable object — deploy/$d changed under each of $UNDO_ATTEMPTS guarded writes (resourceVersion $c_rv, now $n_rv), though every re-decision still found it this run's. Nothing was reverted. See docs/RUNBOOK.md \"No undo was attempted\""
      diag "$d"; rm -rf "$UNDO_DIR"; return 4
    fi
    echo "the guarded write was refused (resourceVersion $c_rv -> $n_rv): re-deciding on a fresh read"
  done
  rm -rf "$UNDO_DIR"
  if [ "$b_images" = new ]; then # gone with its pods (foreground deletion)
    for ((attempt = 1; attempt <= SETTLE_TRIES; attempt++)); do
      if not_there "$d"; then echo "removed deploy/$d, which this run had made"; return 1; fi
      sleep "$SETTLE_SLEEP"
    done
    echo "::error::recovery INCOMPLETE: deploy/$d, which this run had made, is still being deleted. See docs/RUNBOOK.md \"Undo did not complete\""
    return 3
  fi
  wait_rollout "$d" "$t"; local w=$?
  if ! after=$(read_state "$d"); then
    echo "::error::recovery INCOMPLETE: cannot read deploy/$d after the undo. Baseline: revision $b_rev, $b_images. See docs/RUNBOOK.md \"Undo did not complete\""
    return 3
  fi
  IFS=$'\t' read -r _ _ a_images <<<"$after"
  if [ $w -ne 0 ] || [ "$a_images" != "$b_images" ]; then
    echo "::error::recovery INCOMPLETE: after the undo deploy/$d runs '$a_images' (rollout $([ $w -eq 0 ] && echo complete || echo 'NOT complete')); baseline was revision $b_rev, '$b_images'. See docs/RUNBOOK.md \"Undo did not complete\""
    diag "$d"
    return 3
  fi
  echo "rolled back deploy/$d: verified on the baseline image $b_images (baseline revision $b_rev, now revision ${after%%$'\t'*}), rollout complete"
  return 1
}

# undo_all <failed-deployment> <baseline-file> <applied-file> <timeout> <deployment>=<image>...
# Undoes everything this run changed, by THE RULE for each (above, "SEVERAL AT
# ONCE"). Returns the exit code the caller should exit with.
undo_all() {
  local failed=$1 file=$2 afile=$3 t=$4 pair d img b_gen a_gen rc worst=0 door=""
  shift 4
  for pair in "$@" ""; do
    if [ -z "$pair" ]; then # the last turn: the door, once no host is in its way
      [ -n "$door" ] || break
      if [ "$worst" -gt 1 ]; then
        echo "::error::deploy/server was left as it is, because not every host is undone. See docs/RUNBOOK.md \"No undo was attempted\""
        break
      fi
      pair=$door
    elif [ "${pair%%=*}" = server ]; then
      door=$pair; continue
    fi
    d=${pair%%=*} img=${pair#*=}
    b_gen=$(awk -F'\t' -v d="$d" '$1 == d { print $3 }' "$file")
    a_gen=$(awk -F'\t' -v d="$d" '$1 == d { print $3 }' "$afile" 2>/dev/null)
    if [ "$d" != "$failed" ] && [ -n "$a_gen" ] && [ "$a_gen" = "$b_gen" ]; then
      echo "deploy/$d: not changed by this run"; continue
    fi
    guarded_undo "$d" "$file" "$afile" "$img" "$t"; rc=$?
    [ "$rc" -le "$worst" ] || worst=$rc
  done
  return "$worst"
}
