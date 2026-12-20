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
#   3. applied revision != baseline revision (this run's apply changed
#      something -- not a no-op rollout);
#   4. current revision == applied revision AND current generation ==
#      applied generation (the deployment has not moved on since: no
#      restart, scale, pause or template change by anyone else);
#   5. its image is the image this run applied.
# Nothing these scripts run before the undo changes generation or
# revision (rollout status and the smoke pod do not touch the Deployment).
# The undo is explicit -- `rollout undo --to-revision=<baseline revision>`
# -- then waited on, then VERIFIED by image (undoing to revision N creates a
# new revision number with N's template, so numbers prove nothing).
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
# earlier would record the previous revision. Bounded: SETTLE_TRIES x
# SETTLE_SLEEP.
SETTLE_TRIES=${SETTLE_TRIES:-30}
SETTLE_SLEEP=${SETTLE_SLEEP:-1}
read_settled_state() {
  local d=$1 out rev gen obs img i
  for ((i = 1; i <= SETTLE_TRIES; i++)); do
    if out=$(k get "deploy/$d" -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}{"\t"}{.metadata.generation}{"\t"}{.status.observedGeneration}{"\t"}{.spec.template.spec.containers[*].image}' 2>/dev/null); then
      IFS=$'\t' read -r rev gen obs img <<<"$out"
      if [[ $rev =~ ^[0-9]+$ && $gen =~ ^[0-9]+$ && $obs =~ ^[0-9]+$ ]] && [ "$obs" -ge "$gen" ] && [ -n "$img" ]; then
        printf '%s\t%s\t%s\n' "$rev" "$gen" "$img"
        return 0
      fi
    fi
    [ "$i" -lt "$SETTLE_TRIES" ] && sleep "$SETTLE_SLEEP"
  done
  return 1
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

# guarded_undo <deployment> <baseline-file> <applied-image-or-empty> <timeout>
# Applies THE RULE above; returns the exit code the caller should exit with.
guarded_undo() {
  local d=$1 file=$2 afile=$3 applied=$4 t=$5 base app cur b_rev b_images a_rev a_gen c_rev c_gen c_images after a_images
  if ! base=$(baseline_of "$file" "$d"); then
    echo "::error::no undo: no baseline recorded for deploy/$d"
    return 4
  fi
  IFS=$'\t' read -r b_rev _ b_images <<<"$base"
  echo "baseline deploy/$d: revision $b_rev, image $b_images"
  if [ -n "$afile" ] && [ -r "$afile" ] && app=$(baseline_of "$afile" "$d"); then
    IFS=$'\t' read -r a_rev a_gen _ <<<"$app"
    echo "applied  deploy/$d: revision $a_rev, generation $a_gen"
  else
    a_rev="" a_gen=""
    echo "applied  deploy/$d: <no record>"
  fi
  if ! cur=$(read_state "$d"); then
    echo "::error::no undo: cannot read deploy/$d now (API unreachable?), so this run cannot confirm the change is its own"
    return 4
  fi
  IFS=$'\t' read -r c_rev c_gen c_images <<<"$cur"
  echo "current  deploy/$d: revision $c_rev, generation $c_gen, image $c_images"
  if [ -z "$a_rev" ]; then
    echo "::error::no undo: ownership cannot be established — no applied record for deploy/$d (the state right after this run's apply was never captured)"
    diag "$d"
    return 4
  fi
  if [ "$a_rev" = "$b_rev" ]; then
    echo "::error::no undo: this run did not change deploy/$d (revision $b_rev unchanged by the apply; it was already serving before this run)"
    diag "$d"
    return 4
  fi
  if [ "$c_rev" != "$a_rev" ] || [ "$c_gen" != "$a_gen" ]; then
    echo "::error::no undo: deploy/$d has moved on since this run's apply (applied: revision $a_rev, generation $a_gen; now: revision $c_rev, generation $c_gen) — a restart, scale, pause or template change that is not this run's"
    diag "$d"
    return 4
  fi
  if [ -z "$applied" ]; then
    echo "::error::no undo: no applied image given for deploy/$d, so this run cannot confirm the change is its own"
    diag "$d"
    return 4
  fi
  if [[ " $c_images " != *" $applied "* ]]; then
    echo "::error::no undo: cannot confirm deploy/$d is this run's change (it runs '$c_images', this run applied '$applied'; someone else changed it)"
    diag "$d"
    return 4
  fi
  echo "undoing deploy/$d to baseline revision $b_rev (image $b_images)"
  if ! k rollout undo "deploy/$d" --to-revision="$b_rev"; then
    echo "::error::recovery INCOMPLETE: rollout undo of deploy/$d to revision $b_rev failed. Baseline: revision $b_rev, $b_images; current: revision $c_rev, $c_images. See docs/RUNBOOK.md \"Undo did not complete\""
    diag "$d"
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
