#!/usr/bin/env bash
# Offline test of resolve-candidate.sh's accept path and its git rules
# (#152). Real runs cover the API rejections (docs/QA-STATUS.md), but no
# main run has live artifacts for long, and rule 7 cannot be hit by a real
# run whose head_sha already matched: so a stub `gh` serves canned API
# answers and a throwaway repo with a bare "origin" plays main.
#
#   tools/release/test_resolve_candidate.sh     (exit 0 = all cases pass)
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
RESOLVE=$HERE/resolve-candidate.sh
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT

# --- a repo: main with two commits, a side branch commit not on main.
git init -q --bare "$T/origin.git"
git init -q -b main "$T/work"
cd "$T/work"
git config user.email t@example.invalid
git config user.name t
mkdir server && echo zero >server/a && git add -A && git commit -qm "zero: before the supported floor"
ANCIENT=$(git rev-parse HEAD)
echo one >server/a && git commit -qam "first"
OLD=$(git rev-parse HEAD)
echo two >server/a && git commit -qam "second: the candidate"
MAIN=$(git rev-parse HEAD)
git switch -qc side && echo side >server/a && git commit -qam "side"
SIDE=$(git rev-parse HEAD)
git switch -q main
git remote add origin "$T/origin.git"
git push -q origin main side

# --- stub gh: the run and artifact answers come from FAKE_RUN / FAKE_ARTS
# (already in the --jq output shape, tab-separated).
mkdir "$T/bin"
cat >"$T/bin/gh" <<'EOF'
#!/usr/bin/env bash
case "$2" in
  */artifacts*) printf '%b' "$FAKE_ARTS" ;;
  */actions/runs/*) [ -n "$FAKE_RUN" ] || exit 1; printf '%b\n' "$FAKE_RUN" ;;
  *) exit 1 ;;
esac
EOF
chmod +x "$T/bin/gh"
# The floor (rule 9) is OLD here; ANCIENT is before it.
export PATH="$T/bin:$PATH" REPO=o/r GITHUB_OUTPUT="" GITHUB_ACTIONS="" RELEASE_MIN_REV="$OLD"

run_row() { # sha [event] [branch] [conclusion]
  printf 'o/r\to/r\t.github/workflows/ci.yml\tci\t%s\t%s\tcompleted\t%s\t%s\t2\thttps://x/runs/7' \
    "${2:-push}" "${3:-main}" "${4:-success}" "$1"
}
arts_for() { # sha expired
  printf '11\tclient-linux\t%s\t7\t%s\t2026-12-01T00:00:00Z\\n12\tclient-windows\t%s\t7\t%s\t2026-12-01T00:00:00Z\\n' "$2" "$1" "$2" "$1"
}

fails=0
expect() { # name want(accept|reject) pattern sha [flag]
  local name=$1 want=$2 pat=$3 sha=$4 out rc=0
  out=$("$RESOLVE" ${5:+"$5"} 7 "$sha" 2>&1) || rc=$?
  if { [ "$want" = accept ] && [ $rc -eq 0 ]; } || { [ "$want" = reject ] && [ $rc -ne 0 ]; }; then
    if grep -q -- "$pat" <<<"$out"; then echo "ok   $name"; return; fi
  fi
  echo "FAIL $name (exit $rc)"; printf '     %s\n' "$out"; fails=$((fails + 1))
}

FAKE_RUN=$(run_row "$MAIN") FAKE_ARTS=$(arts_for "$MAIN" false) \
  expect "main head, live artifacts -> accepted" accept "build_id=$(git rev-parse --short "$MAIN:server")" "$MAIN"
FAKE_RUN=$(run_row "$MAIN") FAKE_ARTS=$(arts_for "$MAIN" false) \
  expect "accept emits artifact ids" accept "windows_artifact_id=12" "$MAIN"
FAKE_RUN=$(run_row "$OLD") FAKE_ARTS=$(arts_for "$OLD" false) \
  expect "ancestor of main -> accepted (rollback candidate)" accept "subject=first" "$OLD"
FAKE_RUN=$(run_row "$SIDE") FAKE_ARTS=$(arts_for "$SIDE" false) \
  expect "commit not on main -> rule 7" reject "rule 7" "$SIDE"
FAKE_RUN=$(run_row "$MAIN") FAKE_ARTS=$(arts_for "$MAIN" true) \
  expect "expired artifacts -> rule 8 + re-run advice" reject "Re-run CI for this commit" "$MAIN"
FAKE_RUN=$(run_row "$MAIN") FAKE_ARTS=$(arts_for "$OLD" false) \
  expect "artifacts of another sha -> rule 8" reject "rule 8" "$MAIN"
FAKE_RUN=$(run_row "$MAIN") FAKE_ARTS='' \
  expect "no artifacts -> rule 8" reject "rule 8" "$MAIN"
FAKE_RUN=$(run_row "$MAIN" pull_request) FAKE_ARTS='' \
  expect "pull_request run -> rule 4" reject "rule 4" "$MAIN"
FAKE_RUN=$(run_row "$MAIN" push side) FAKE_ARTS='' \
  expect "push to another branch -> rule 4" reject "rule 4" "$MAIN"
FAKE_RUN=$(run_row "$MAIN" push main failure) FAKE_ARTS='' \
  expect "failed run -> rule 5" reject "rule 5" "$MAIN"
FAKE_RUN=$(run_row "$OLD") FAKE_ARTS='' \
  expect "run of another sha -> rule 6" reject "rule 6" "$MAIN"
FAKE_RUN='' FAKE_ARTS='' \
  expect "unknown run -> rule 2" reject "rule 2" "$MAIN"
FAKE_RUN=$(run_row "$MAIN" | sed 's/^o\/r\to\/r/o\/r\tfork\/r/') FAKE_ARTS='' \
  expect "fork head -> rule 2" reject "rule 2" "$MAIN"
FAKE_RUN=$(run_row "$MAIN" | sed 's#\.github/workflows/ci\.yml\tci#.github/workflows/deploy.yml\tdeploy#') FAKE_ARTS='' \
  expect "another workflow -> rule 3" reject "rule 3" "$MAIN"
FAKE_RUN=$(run_row "$MAIN") FAKE_ARTS='' \
  expect "short sha -> rule 1" reject "rule 1" "${MAIN:0:7}"
# --rehearsal: a PR run (head not on main) is a rehearsal-only candidate.
FAKE_RUN=$(run_row "$SIDE" pull_request side) FAKE_ARTS=$(arts_for "$SIDE" false) \
  expect "PR run without --rehearsal -> rule 4" reject "rule 4" "$SIDE"
FAKE_RUN=$(run_row "$SIDE" pull_request side) FAKE_ARTS=$(arts_for "$SIDE" false) \
  expect "PR run with --rehearsal -> accepted, rehearsal_only=true" accept "rehearsal_only=true" "$SIDE" --rehearsal
FAKE_RUN=$(run_row "$SIDE" pull_request side) FAKE_ARTS=$(arts_for "$SIDE" false) \
  expect "PR run with --rehearsal says so loudly" accept "ACCEPTED FOR REHEARSAL ONLY" "$SIDE" --rehearsal
FAKE_RUN=$(run_row "$SIDE" pull_request side | sed 's/^o\/r\to\/r/o\/r\tfork\/r/') FAKE_ARTS=$(arts_for "$SIDE" false) \
  expect "fork-head PR with --rehearsal -> rule 2" reject "rule 2" "$SIDE" --rehearsal
FAKE_RUN=$(run_row "$SIDE" pull_request side) FAKE_ARTS=$(arts_for "$SIDE" true) \
  expect "PR run with --rehearsal, expired artifacts -> rule 8" reject "rule 8" "$SIDE" --rehearsal
FAKE_RUN=$(run_row "$SIDE" pull_request side) FAKE_ARTS=$(arts_for "$SIDE" false) \
  expect "PR run with --rehearsal, wrong sha -> rule 6" reject "rule 6" "$MAIN" --rehearsal
FAKE_RUN=$(run_row "$MAIN") FAKE_ARTS=$(arts_for "$MAIN" false) \
  expect "push to main with --rehearsal -> accepted, rehearsal_only=false" accept "rehearsal_only=false" "$MAIN" --rehearsal
FAKE_RUN=$(run_row "$SIDE" push side) FAKE_ARTS=$(arts_for "$SIDE" false) \
  expect "push to another branch with --rehearsal -> rule 4" reject "rule 4" "$SIDE" --rehearsal
FAKE_RUN=$(run_row "$SIDE") FAKE_ARTS=$(arts_for "$SIDE" false) \
  expect "push run with --rehearsal, sha not on main -> rule 7" reject "rule 7" "$SIDE" --rehearsal
FAKE_RUN=$(run_row "$MAIN") FAKE_ARTS=$(arts_for "$MAIN" false) \
  expect "strict accept emits rehearsal_only=false" accept "rehearsal_only=false" "$MAIN"
FAKE_RUN=$(run_row "$ANCIENT") FAKE_ARTS=$(arts_for "$ANCIENT" false) \
  expect "candidate older than the supported floor -> rule 9" reject "rule 9" "$ANCIENT"
FAKE_RUN=$(run_row "$OLD") FAKE_ARTS=$(arts_for "$OLD" false) \
  expect "candidate AT the floor -> accepted" accept "sha=$OLD" "$OLD"
# The tooling runs from the dispatch revision: a candidate that has no
# tools/release/ at all (every commit here; main before #158) is eligible.
[ -z "$(git ls-tree "$MAIN" tools)" ] || { echo "FAIL fixture: candidate unexpectedly has tools/"; fails=$((fails + 1)); }
FAKE_RUN=$(run_row "$MAIN") FAKE_ARTS=$(arts_for "$MAIN" false) \
  expect "candidate without tools/release (pre-#158) -> accepted" accept "build_id=" "$MAIN"

if [ $fails -ne 0 ]; then echo "resolve-candidate: $fails case(s) failed"; exit 1; fi
echo "resolve-candidate: all cases pass"
