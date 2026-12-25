#!/usr/bin/env bash
# Refuse a stale production run (#152, review of #158).
#
#   tools/release/check-not-superseded.sh <velopack-version> [--live-build <build-id>]
#
# Serialization alone does not keep versions increasing: if release N fails
# while packing and N+1 then publishes, "re-run failed jobs" on N would
# publish 1.0.N -- older than what clients already have, so Velopack never
# offers it -- and would skip N's rollout and smoke while N+1's server is
# live. So, run at the START of the production deploy job and again in the
# release job immediately before publishing:
#
#   1. no release (published, prerelease, or draft where the token can see
#      drafts) carries a Velopack version >= this run's version
#   2. the downloads address (downloads.sh) serves no version > this run's.
#      Not >=: the release job uploads there first, so a retry after the
#      GitHub step failed finds its own version
#   3. with --live-build (release job only): the public /version serves this
#      candidate's build, i.e. nothing replaced or rolled back the rollout
#      this run verified
#
# Published versions are read from release ASSET NAMES
# (SpaceAdventure-<version>-[linux-]{full,delta}.nupkg), across every
# release (paginated). Why assets: they are what Velopack itself publishes
# and what clients update from; the tag (vYYYY.MM.DD-sha7) and title carry
# no version, and the releases.*.json feeds would need a download per
# release. A release with no nupkg (pre-Velopack zips) carries no version
# and cannot supersede anything. Drafts are listed only to a token with
# contents: write (the release job); the deploy job's read token sees
# published releases and prereleases, which is where a superseding
# release lives once it has finished.
#
# Env: GITHUB_REPOSITORY (or REPO), GH_TOKEN; LIVE_URL overrides the public
# /version URL (tests use file://), DOWNLOADS_URL the downloads address.
set -euo pipefail

usage() { echo "usage: $0 <version> [--live-build <build-id>]" >&2; exit 2; }
[ $# -ge 1 ] || usage
V=$1; shift
LIVE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --live-build) LIVE=${2:-}; [ -n "$LIVE" ] || usage; shift 2 ;;
    *) usage ;;
  esac
done
[[ $V =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "check-not-superseded: '$V' is not a x.y.z version" >&2; exit 2; }
REPO=${REPO:-$GITHUB_REPOSITORY}
LIVE_URL=${LIVE_URL:-https://api.sunwarddivide.com/version}
DOWNLOADS_URL=${DOWNLOADS_URL:-https://downloads.sunwarddivide.com}

die() {
  echo "SUPERSEDED: $*" >&2
  [ -n "${GITHUB_ACTIONS:-}" ] && echo "::error title=stale run::$*" >&2
  exit 1
}

# tag <TAB> asset name, one line per nupkg asset.
# $t below is a jq variable, not a shell one.
# shellcheck disable=SC2016
assets=$(gh api --paginate "repos/$REPO/releases?per_page=100" \
  --jq '.[] | .tag_name as $t | .assets[] | select(.name | endswith(".nupkg")) | $t + "\t" + .name')

# The same lines for what the downloads address serves; its feed names the
# files. A 404 is a bucket with no release yet; no answer at all stops the
# run, which could not publish there either.
reply=$(curl -sS --max-time 20 -w '\n%{http_code}' "$DOWNLOADS_URL/releases.win.json") || true
code=${reply##*$'\n'}
case "$code" in
  200)
    names=$(grep -oE 'SpaceAdventure-[0-9]+\.[0-9]+\.[0-9]+-(full|delta)\.nupkg' <<<"$reply") ||
      { echo "check-not-superseded: $DOWNLOADS_URL/releases.win.json names no package" >&2; exit 1; }
    while read -r name; do assets+=$'\n'"$DOWNLOADS_URL"$'\t'"$name"; done <<<"$names" ;;
  404) echo "nothing published at $DOWNLOADS_URL yet" ;;
  *) echo "check-not-superseded: $DOWNLOADS_URL/releases.win.json does not answer (HTTP $code)" >&2; exit 1 ;;
esac

# The release holding the highest version, numerically, that is >= ours
# (> ours at the downloads address), if any.
hit=$(awk -F'\t' -v mine="$V" -v downloads="$DOWNLOADS_URL" '
  function key(v,   p) { split(v, p, "."); return sprintf("%09d%09d%09d", p[1], p[2], p[3]) }
  {
    if (match($2, /^SpaceAdventure-[0-9]+\.[0-9]+\.[0-9]+-/)) {
      v = substr($2, 16, RLENGTH - 16)
      if ((key(v) > key(mine) || (key(v) == key(mine) && $1 != downloads)) && (best == "" || key(v) > key(best))) { best = v; tag = $1 }
    }
  }
  END { if (best != "") print tag "\t" best }' <<<"$assets")
if [ -n "$hit" ]; then
  IFS=$'\t' read -r tag ver <<<"$hit"
  die "superseded by $tag (Velopack $ver >= this run's $V): a newer release exists, so this run must not publish or redeploy. Dispatch again (a fresh run gets a higher version) — do not re-run this one"
fi
echo "not superseded: no release carries a Velopack version >= $V"

[ -n "$LIVE" ] || exit 0
# Same patience as make check-server: a few tries, short timeouts -- a
# blip at the edge must not fail a correct release, a different build must.
got=""
for _ in 1 2 3 4 5 6; do
  got=$(curl -fsS --max-time 5 "$LIVE_URL" 2>/dev/null | head -1 || true)
  [ "$got" = "$LIVE" ] && break
  sleep "${LIVE_RETRY_SLEEP:-5}"
done
if [ "$got" != "$LIVE" ]; then
  die "the live server is '${got:-unreachable}', not this candidate's $LIVE: something replaced or rolled back this run's rollout. Nothing published; dispatch again"
fi
echo "live server is $LIVE (this candidate)"
