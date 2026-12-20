#!/usr/bin/env bash
# Resolve and verify a release candidate (#152).
#
#   tools/release/resolve-candidate.sh [--rehearsal] <ci-run-id> <40-char-sha>
#
# --rehearsal (deploy.yml passes it only for target=rehearsal): rule 4 also
# accepts a pull_request run (any head branch) and rule 7 is skipped for
# it, so a PR can be rehearsed before it merges. Every other rule holds,
# head repo == this repo included (no forks). Output rehearsal_only=true
# marks such a candidate; the production deploy job re-runs this script
# WITHOUT the flag and refuses it.
#
# A candidate is ONE successful `ci` run of a push to main in this
# repository, named together with the exact commit the maintainer confirms.
# Every rule below must hold, or the script names the rule that failed and
# exits non-zero -- deploy.yml runs it before anything writes to production.
#
#   1. run id is a number, sha is a full 40-char lowercase hex sha
#   2. the run exists in THIS repository (not a fork's head)
#   3. the run is of workflow ci (.github/workflows/ci.yml)
#   4. event push, head branch main
#   5. status completed, conclusion success
#   6. the run's head_sha equals the sha given (no prefixes, no "latest")
#   7. the sha is main, or an ancestor of main
#   8. artifacts client-linux and client-windows exist for that run and
#      that sha, and have not expired
#   9. the sha contains the oldest revision this release path supports,
#      66ccf37 (2026-09-30): its deploy/prod carries Alloy (the deploy job
#      waits on deploy/alloy) and its ci.yml exports Windows (7d8a5ef).
#      Older builds: revert on main and release that (RUNBOOK "Roll back").
#
# The release TOOLING (this script, smoke, pack...) always comes from the
# dispatch revision, never from the candidate, so a candidate that predates
# tools/release/ is fine.
#
# Read-only: gh api GETs and a `git fetch` of main. Usable locally (gh
# logged in, run from a clone) and in the workflow (GH_TOKEN set).
#
# Output: key=value lines on stdout, and appended to $GITHUB_OUTPUT when set:
#   sha short_sha build_id run_id run_attempt run_url subject
#   linux_artifact_id windows_artifact_id rehearsal_only
# Diagnostics go to stderr.
set -euo pipefail

die() {
  echo "REJECTED: $*" >&2
  [ -n "${GITHUB_ACTIONS:-}" ] && echo "::error title=candidate rejected::$*" >&2
  exit 1
}

REHEARSAL=false
if [ "${1:-}" = --rehearsal ]; then REHEARSAL=true; shift; fi
[ $# -eq 2 ] || { echo "usage: $0 [--rehearsal] <ci-run-id> <40-char-sha>" >&2; exit 2; }
RUN_ID=$1
SHA=$2
CI_PATH=.github/workflows/ci.yml

# Rule 1 -- before any API call, so garbage never becomes a URL.
[[ $RUN_ID =~ ^[0-9]+$ ]] || die "rule 1: run id '$RUN_ID' is not a number"
[[ $SHA =~ ^[0-9a-f]{40}$ ]] || die "rule 1: sha '$SHA' is not a full 40-character lowercase commit sha (no short shas, no branch names)"

REPO=${REPO:-${GITHUB_REPOSITORY:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}}

# One GET, fields tab-separated. A 404 (another repository's run, a deleted
# run, a made-up number) fails here.
if ! run=$(gh api "repos/$REPO/actions/runs/$RUN_ID" --jq \
  '[.repository.full_name, (.head_repository.full_name // ""), .path, .name, .event, .head_branch, .status, (.conclusion // ""), .head_sha, .run_attempt, .html_url] | @tsv' 2>/dev/null); then
  die "rule 2: run $RUN_ID not found in $REPO"
fi
IFS=$'\t' read -r r_repo r_head_repo r_path r_name r_event r_branch r_status r_concl r_sha r_attempt r_url <<<"$run"

[ "$r_repo" = "$REPO" ] || die "rule 2: run $RUN_ID belongs to $r_repo, not $REPO"
[ "$r_head_repo" = "$REPO" ] || die "rule 2: run $RUN_ID built code from $r_head_repo, not $REPO"
[ "$r_path" = "$CI_PATH" ] || die "rule 3: run $RUN_ID is workflow '$r_name' ($r_path), not ci ($CI_PATH)"
PR_CANDIDATE=false
if [ "$REHEARSAL" = true ] && [ "$r_event" = pull_request ]; then
  PR_CANDIDATE=true
else
  [ "$r_event" = push ] || die "rule 4: run $RUN_ID was triggered by '$r_event', not a push to main"
  [ "$r_branch" = main ] || die "rule 4: run $RUN_ID ran on branch '$r_branch', not main"
fi
[ "$r_status" = completed ] || die "rule 5: run $RUN_ID is '$r_status', not completed"
[ "$r_concl" = success ] || die "rule 5: run $RUN_ID concluded '${r_concl:-none}', not success"
[ "$r_sha" = "$SHA" ] || die "rule 6: run $RUN_ID tested $r_sha, not the confirmed $SHA"

# Rule 7. Fetch main fresh: the check is against main as it is now, not as
# this clone last saw it. The candidate commit must be in the local object
# store too, for the server build id below.
git fetch --quiet origin main 2>/dev/null || die "rule 7: cannot fetch origin main"
if ! git cat-file -e "$SHA^{commit}" 2>/dev/null; then
  git fetch --quiet origin "$SHA" 2>/dev/null || true
fi
git cat-file -e "$SHA^{commit}" 2>/dev/null || die "rule 7: commit $SHA is not fetchable from origin"
if [ "$PR_CANDIDATE" = false ]; then
  git merge-base --is-ancestor "$SHA" origin/main || die "rule 7: $SHA is not on main (not main's head or one of its ancestors)"
fi

# Rule 8. Pick, per name, the newest unexpired artifact of THIS run built
# from THIS sha (a re-run of the run uploads a second copy under the same
# name; the first may be expired).
arts=$(gh api "repos/$REPO/actions/runs/$RUN_ID/artifacts?per_page=100" --jq \
  '.artifacts[] | [.id, .name, .expired, (.workflow_run.id // 0), (.workflow_run.head_sha // ""), .created_at] | @tsv')
pick() {
  awk -F'\t' -v n="$1" -v id="$RUN_ID" -v sha="$SHA" \
    '$2 == n && $3 == "false" && $4 == id && $5 == sha { print $6 "\t" $1 }' <<<"$arts" | sort | tail -1 | cut -f2
}
LINUX_ID=$(pick client-linux)
WIN_ID=$(pick client-windows)
missing=()
[ -n "$LINUX_ID" ] || missing+=(client-linux)
[ -n "$WIN_ID" ] || missing+=(client-windows)
if [ ${#missing[@]} -gt 0 ]; then
  die "rule 8: run $RUN_ID has no unexpired ${missing[*]} artifact (CI exports expire: 14 days for main pushes, 3 for pull requests). Re-run CI for this commit to rebuild verified artifacts: \`gh run rerun $RUN_ID\` (possible within 30 days of the run; see docs/RUNBOOK.md \"Expired artifacts\"), then dispatch again with the same run id and sha"
fi

MIN_REV=${RELEASE_MIN_REV:-66ccf37b1b936a9e83989bfdaf9688041d57d266}
git merge-base --is-ancestor "$MIN_REV" "$SHA" 2>/dev/null \
  || die "rule 9: $SHA predates ${MIN_REV:0:7}, the oldest revision this release path supports (docs/RUNBOOK.md \"Roll back\": revert on main and release that)"

BUILD_ID=$(git rev-parse --short "$SHA:server")
SUBJECT=$(git log -1 --format=%s "$SHA")

emit() {
  echo "$1=$2"
  if [ -n "${GITHUB_OUTPUT:-}" ]; then echo "$1=$2" >>"$GITHUB_OUTPUT"; fi
}
if [ "$PR_CANDIDATE" = true ]; then
  echo "ACCEPTED FOR REHEARSAL ONLY: run $RUN_ID is a pull_request run on '$r_branch' (head $SHA, not on main). The client exports were built from GitHub's merge of that head into main, the server image is built from the head itself. Production refuses this candidate." >&2
  [ -n "${GITHUB_ACTIONS:-}" ] && echo "::warning title=REHEARSAL-ONLY candidate::pull request run $RUN_ID ($r_branch); production refuses it" >&2
else
  echo "ACCEPTED: run $RUN_ID (attempt $r_attempt) is a successful ci push run on main for $SHA" >&2
fi
emit sha "$SHA"
emit short_sha "${SHA:0:7}"
emit build_id "$BUILD_ID"
emit run_id "$RUN_ID"
emit run_attempt "$r_attempt"
emit run_url "$r_url"
emit subject "$SUBJECT"
emit linux_artifact_id "$LINUX_ID"
emit windows_artifact_id "$WIN_ID"
emit rehearsal_only "$PR_CANDIDATE"
