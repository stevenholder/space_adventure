#!/usr/bin/env bash
# Release notes for a candidate (#152): a fixed header (what is live, how to
# run the downloads) + what changed since the previous v* tag, bounded by
# the pinned sha -- never by "latest main".
#
#   tools/release/notes.sh <tag> <sha> <prev-tag-or-empty> <server-build-id>  > notes.md
#
# What changed: GitHub's generated notes (merged PR titles, new
# contributors, full-changelog link). That endpoint wants contents: write;
# with a read-only token (the rehearsal) it falls back to the commit
# subjects of the same range, so the rehearsal still shows the bounds.
set -euo pipefail

[ $# -eq 4 ] || { echo "usage: $0 <tag> <sha> <prev-tag> <build-id>" >&2; exit 2; }
TAG=$1 SHA=$2 PREV=$3 BUILD=$4
R=$GITHUB_REPOSITORY

WARN='The build is not code-signed yet, so SmartScreen shows "Windows protected your PC" the first time: click **More info → Run anyway**.'
[ -z "${SIGNING_ACCOUNT:-}" ] || WARN='SmartScreen may still show "Windows protected your PC" until enough people have installed it: click **More info → Run anyway**.'

cat <<EOF
Live now at **wss://api.sunwarddivide.com/ws** — server build \`$BUILD\`, commit \`${SHA:0:7}\`.

### Install once, then it updates itself
- **Windows**: run \`SpaceAdventure-win-Setup.exe\`. It installs and starts the game, and later launches update it automatically before connecting. $WARN
- **Linux**: download \`SpaceAdventure.AppImage\`, then run \`chmod +x SpaceAdventure.AppImage && ./SpaceAdventure.AppImage\`. It updates itself in place.

Coming from a zip release? Those builds can't update themselves, so install once from above. The game connects to the live server by itself.

Another server: \`SpaceAdventure.exe -- -serverUrl ws://host:port/ws\`. Move with WASD, look with the mouse, E interacts, K skills, M map, J journal, Esc frees the cursor.

EOF

args=(-f tag_name="$TAG" -f target_commitish="$SHA")
[ -n "$PREV" ] && args+=(-f previous_tag_name="$PREV")
if gh api "repos/$R/releases/generate-notes" "${args[@]}" --jq .body 2>/dev/null; then
  exit 0
fi
echo "(generated notes need contents: write; commit subjects ${PREV:-<first>}..${SHA:0:7} instead)" >&2
if [ -n "$PREV" ]; then
  echo "## Commits since $PREV"
  gh api "repos/$R/compare/$PREV...$SHA" --jq '.commits[] | "- " + (.commit.message | split("\n")[0]) + " (" + .sha[0:7] + ")"'
else
  echo "## Commits"
  git log --format='- %s (%h)' "$SHA" | head -50
fi
