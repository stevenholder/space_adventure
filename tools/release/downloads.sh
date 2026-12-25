#!/usr/bin/env bash
# The game's downloads: the Cloudflare R2 bucket and its public address,
# which the launcher and the site read (docs/RUNBOOK.md "Where the downloads
# live").
#
#   tools/release/downloads.sh check                 the token writes to the bucket, and the public address serves it
#   tools/release/downloads.sh publish <version>     upload ./publish (what pack.sh left), then check it is public
#
# `check` leaves nothing behind. `publish` uploads the signatures launchers ask
# for (update-signature.py), the packages, then the feed that names them, then
# deletes the releases past the newest KEEP (their signatures stay: 300 bytes);
# a second run of the same version skips what is already there.
#
# Env: R2_ENDPOINT (https://<account>.r2.cloudflarestorage.com),
# R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY. Tests override R2_BUCKET and
# DOWNLOADS_URL.
set -euo pipefail

usage() { echo "usage: $0 check | publish <version>" >&2; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd)
BUCKET=${R2_BUCKET:-sunward-releases}
URL=${DOWNLOADS_URL:-https://downloads.sunwarddivide.com}
KEEP=5 # a release is about 0.7 GB, and the free tier holds 10

die() {
  echo "downloads: $*" >&2
  [ -n "${GITHUB_ACTIONS:-}" ] && echo "::error title=downloads::$*" >&2
  exit 1
}

for v in R2_ENDPOINT R2_ACCESS_KEY_ID R2_SECRET_ACCESS_KEY; do
  [ -n "${!v:-}" ] || die "$v is not set in the production-release environment (RUNBOOK \"Where the downloads live\")"
done
R2_ENDPOINT=${R2_ENDPOINT%/}
[[ $R2_ENDPOINT =~ ^(https://[a-z0-9.]+\.r2\.cloudflarestorage\.com|http://127\.0\.0\.1:[0-9]+)$ ]] ||
  die "R2_ENDPOINT must be https://<account id>.r2.cloudflarestorage.com, with no bucket name after it"

# r2 <key> [curl args]: a signed request; prints the status. The keys go in
# on stdin, never on a command line.
r2() {
  local key=$1; shift
  printf 'user = "%s:%s"\n' "$R2_ACCESS_KEY_ID" "$R2_SECRET_ACCESS_KEY" |
    curl -sS -K - --aws-sigv4 aws:amz:auto:s3 --max-time 30 -o /dev/null -w '%{http_code}' "$@" "$R2_ENDPOINT/$BUCKET/$key" || true
}

check() {
  local key code got=""
  key=probe/$(date +%s)-$RANDOM
  code=$(r2 "$key" -X PUT --data-binary "$key")
  [ "$code" = 200 ] || die "the bucket '$BUCKET' refused a test file (HTTP $code): is the token expired, or not read and write on this bucket?"
  for _ in 1 2 3; do
    got=$(curl -fsS --max-time 10 "$URL/$key" 2>/dev/null || true)
    [ "$got" = "$key" ] && break
    sleep "${RETRY_SLEEP:-3}"
  done
  code=$(r2 "$key" -X DELETE)
  [ "$got" = "$key" ] || die "$URL does not serve the bucket '$BUCKET': is the custom domain connected and active?"
  [ "$code" = 204 ] || die "the token may not delete from the bucket '$BUCKET' (HTTP $code), so old releases would pile up"
  echo "downloads: the token writes to $BUCKET, and $URL serves it"
}

# served <file name on the site>: its size there equals ./publish's.
served() {
  local want got
  want=$(wc -c <"publish/$1" | tr -d ' ')
  got=$(curl -fsSI --max-time 30 "$URL/$1?v=$V" | tr -d '\r' | awk 'tolower($1) == "content-length:" { print $2 }') || true
  [ "$got" = "$want" ] || die "$URL/$1 is ${got:-not there}, not the $want bytes just uploaded"
}

publish() {
  local c f feed
  [[ $V =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "'$V' is not a x.y.z version"
  [ -d publish ] || die "no ./publish: pack.sh makes it"
  python3 "$HERE/update-signature.py" check "$V" || die "nothing was uploaded: launchers would refuse $V"
  # Before the feed: a launcher asks for its signature as soon as that names a version.
  for f in publish/*.sig; do
    c=$(r2 "${f##*/}" -X PUT --data-binary "@$f")
    [ "$c" = 200 ] || die "the bucket refused ${f##*/} (HTTP $c)"
    curl -fsS --max-time 30 "$URL/${f##*/}" | cmp -s - "$f" || die "$URL/${f##*/} is not the file just uploaded"
  done
  export VPK_KEY_ID=$R2_ACCESS_KEY_ID VPK_SECRET=$R2_SECRET_ACCESS_KEY
  for c in linux win; do
    vpk upload s3 -o publish --channel "$c" --endpoint "$R2_ENDPOINT" --region auto \
      --bucket "$BUCKET" --keepMaxReleases "$KEEP"
  done
  for c in linux win; do
    feed=$(curl -fsS --max-time 30 "$URL/releases.$c.json") || die "$URL/releases.$c.json does not answer"
    for f in publish/*.nupkg; do
      f=${f##*/}
      case "$c:$f" in linux:*-linux-*|win:*) ;; *) continue ;; esac
      case "$c:$f" in win:*-linux-*) continue ;; esac
      grep -qF "\"$f\"" <<<"$feed" || die "$URL/releases.$c.json does not name $f"
      served "$f"
    done
  done
  served SpaceAdventure.AppImage
  served SpaceAdventure-win-Setup.exe
  echo "downloads: $V is public at $URL"
}

case "${1:-}" in
  check) [ $# -eq 1 ] || usage; check ;;
  publish) [ $# -eq 2 ] || usage; V=$2; publish ;;
  *) usage ;;
esac
