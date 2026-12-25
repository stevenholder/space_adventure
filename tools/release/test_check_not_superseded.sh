#!/usr/bin/env bash
# Offline test of check-not-superseded.sh (#152, review of #158): the stale
# retry ordering. A stub `gh` serves the releases' nupkg assets; LIVE_URL
# is a file:// "public /version".
#
#   tools/release/test_check_not_superseded.sh     (exit 0 = all cases pass)
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
CHECK=$HERE/check-not-superseded.sh
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT

mkdir "$T/bin"
cat >"$T/bin/gh" <<'EOF'
#!/usr/bin/env bash
# `gh api --paginate repos/o/r/releases?... --jq ...` -> "tag<TAB>asset" lines
cat "$FAKE_RELEASES"
EOF
# The downloads address: $FAKE_FEED is its feed, no file = 404, "down" = no
# answer. Every other address is the real curl's.
REAL_CURL=$(command -v curl); export REAL_CURL
cat >"$T/bin/curl" <<'EOF'
#!/usr/bin/env bash
case "$*" in
  *releases.win.json*)
    [ -e "$FAKE_FEED" ] || { printf 'not found\n404'; exit 0; }
    [ "$(cat "$FAKE_FEED")" != down ] || { printf '\n000'; exit 6; }
    cat "$FAKE_FEED"; printf '\n200' ;;
  *) exec "$REAL_CURL" "$@" ;;
esac
EOF
chmod +x "$T/bin/gh" "$T/bin/curl"
export PATH="$T/bin:$PATH" REPO=o/r GITHUB_ACTIONS="" LIVE_RETRY_SLEEP=0
export FAKE_FEED=$T/feed FAKE_RELEASES=$T/releases LIVE_URL=file://$T/version

publish() { # tag version
  printf '%s\tSpaceAdventure-%s-full.nupkg\n%s\tSpaceAdventure-%s-linux-full.nupkg\n%s\tSpaceAdventure.AppImage\n' \
    "$1" "$2" "$1" "$2" "$1" >>"$FAKE_RELEASES"
}
live() { printf '%s' "$1" >"$T/version"; }

fails=0
expect() { # name want(pass|reject) pattern args...
  local name=$1 want=$2 pat=$3 out rc=0; shift 3
  out=$("$CHECK" "$@" 2>&1) || rc=$?
  if { [ "$want" = pass ] && [ $rc -eq 0 ]; } || { [ "$want" = reject ] && [ $rc -ne 0 ]; }; then
    if grep -q -- "$pat" <<<"$out"; then echo "ok   $name"; return; fi
  fi
  echo "FAIL $name (exit $rc)"; printf '     %s\n' "$out"; fails=$((fails + 1))
}

# Before #152's first manual release: 1.0.99 is the newest; a zip-only
# release from before Velopack carries no version.
: >"$FAKE_RELEASES"
printf 'v2026.09.01-0000000\tSpaceAdventure-linux.zip\n' >>"$FAKE_RELEASES"
publish v2026.12.03-25bb96f 1.0.99
live aaa0100

# Run N = 100 (build aaa0100): deploy starts, rolls out, smoke passes,
# then the release job fails while packing. Nothing is published.
expect "N=100 deploy start: not superseded (1.0.99 < 1.0.100, numeric not string)" pass "not superseded" 1.0.100
expect "N=100 release, before pack: not superseded" pass "not superseded" 1.0.100

# Run N+1 = 101 (build bbb0101) is dispatched, deploys and publishes.
live bbb0101
expect "N+1=101 deploy start: not superseded" pass "not superseded" 1.0.101
expect "N+1=101 release, before publish: live is its build" pass "live server is bbb0101" 1.0.101 --live-build bbb0101
publish v2026.12.21-bbbbbbb 1.0.101

# Someone now re-runs N's failed release job (or all of N's failed jobs).
expect "retry of N's deploy job: rejected, superseded by N+1" reject "superseded by v2026.12.21-bbbbbbb (Velopack 1.0.101 >= this run's 1.0.100)" 1.0.100
expect "retry of N's release job, before pack: rejected" reject "superseded by v2026.12.21-bbbbbbb" 1.0.100
expect "retry of N's release job, before publish: rejected" reject "superseded by v2026.12.21-bbbbbbb" 1.0.100 --live-build aaa0100

# A re-run of a run that DID publish (same number) is refused too.
expect "re-run of N+1 after it published: rejected (>=)" reject "superseded by v2026.12.21-bbbbbbb (Velopack 1.0.101 >= this run's 1.0.101)" 1.0.101

# No newer release, but the live server is not this candidate (someone
# rolled back by hand, or another build is live): no publish.
expect "N+2=102, live is another build: rejected" reject "the live server is 'bbb0101', not this candidate's ccc0102" 1.0.102 --live-build ccc0102
rm -f "$T/version"
expect "N+2=102, /version unreachable: rejected" reject "the live server is 'unreachable'" 1.0.102 --live-build ccc0102
live ccc0102
expect "N+2=102, live is its build: passes" pass "live server is ccc0102" 1.0.102 --live-build ccc0102

# A draft left by a failed publish counts (where the token sees drafts).
publish v2026.12.22-ddddddd 1.0.103
expect "draft/prerelease 1.0.103 supersedes 102" reject "superseded by v2026.12.22-ddddddd" 1.0.102

# The downloads address (#527), uploaded to before the GitHub release.
feed() { printf '{"Assets":[{"Version":"%s","FileName":"SpaceAdventure-%s-full.nupkg"}]}' "$1" "$1" >"$FAKE_FEED"; }
expect "nothing at the downloads address yet: passes" pass "nothing published at" 1.0.104
feed 1.0.104
expect "retry after the upload, GitHub step failed: passes" pass "not superseded" 1.0.104
feed 1.0.105
expect "the downloads address is ahead: rejected" reject "superseded by https://downloads.sunwarddivide.com (Velopack 1.0.105 >= this run's 1.0.104)" 1.0.104
feed 1.0.104
publish v2026.12.23-eeeeeee 1.0.104
expect "re-run once both are published: rejected" reject "superseded by v2026.12.23-eeeeeee" 1.0.104
expect "the downloads address is behind: passes" pass "not superseded" 1.0.105
echo '{}' >"$FAKE_FEED"
expect "a feed that names nothing: refused" reject "names no package" 1.0.105
echo down >"$FAKE_FEED"
expect "the downloads address does not answer: refused" reject "does not answer" 1.0.105

expect "bad version argument" reject "not a x.y.z version" 100

if [ $fails -ne 0 ]; then echo "check-not-superseded: $fails case(s) failed"; exit 1; fi
echo "check-not-superseded: all cases pass"
