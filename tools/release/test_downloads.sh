#!/usr/bin/env bash
# downloads.sh against a real S3 server on this machine (adobe/s3mock in
# Docker, which serves its bucket openly, as the public address does), with
# real Velopack packages a few KB big. Needs Docker, dotnet and Linux.
#
#   tools/release/test_downloads.sh     (exit 0 = all cases pass)
#
# S3_SERVER=http://127.0.0.1:<port> uses an empty s3mock that already runs.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
PATH="$PATH:$HOME/.dotnet/tools"
command -v vpk >/dev/null || dotnet tool install -g vpk --version 1.2.161
T=$(mktemp -d)
BOX=""
trap '[ -z "$BOX" ] || docker rm -f "$BOX" >/dev/null; rm -rf "$T"' EXIT
if [ -z "${S3_SERVER:-}" ]; then
  IMAGE=adobe/s3mock:5.2.3
  # Docker Hub answers 502 now and then; this check is required, so try again.
  for wait in 5 15 30 0; do
    docker pull -q "$IMAGE" && break
    [ "$wait" != 0 ] || { echo "test_downloads: cannot pull $IMAGE" >&2; exit 1; }
    sleep "$wait"
  done
  BOX=$(docker run -d --rm -p 127.0.0.1::9090 -e COM_ADOBE_TESTING_S3MOCK_STORE_INITIAL_BUCKETS=sunward-releases "$IMAGE")
  S3_SERVER=http://$(docker port "$BOX" 9090 | head -1)
fi
R2_ENDPOINT=$S3_SERVER
export R2_ENDPOINT R2_ACCESS_KEY_ID=key R2_SECRET_ACCESS_KEY=s3cret-value RETRY_SLEEP=0 GITHUB_ACTIONS=""
export DOWNLOADS_URL=$R2_ENDPOINT/sunward-releases
up=""
for _ in $(seq 60); do curl -fs -o /dev/null "$R2_ENDPOINT/" && { up=1; break; }; sleep 1; done
[ -n "$up" ] || { echo "test_downloads: the S3 server at $R2_ENDPOINT does not answer" >&2; exit 1; }
cd "$T"
export UPDATE_KEYS=$T/update-keys.pem
python3 "$HERE/update-signature.py" new-keys keys
UPDATE_SIGNING_KEY=$(cat keys/update-key.pem)
export UPDATE_SIGNING_KEY

fails=0
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
expect() { # name want(pass|reject) pattern command...
  local name=$1 want=$2 pat=$3 out rc=0; shift 3
  out=$("$@" 2>&1) || rc=$?
  if grep -q s3cret-value <<<"$out"; then bad "$name: printed the key"; return; fi
  if { [ "$want" = pass ] && [ $rc -eq 0 ]; } || { [ "$want" = reject ] && [ $rc -ne 0 ]; }; then
    if grep -q -- "$pat" <<<"$out"; then echo "ok   $name"; return; fi
  fi
  bad "$name (exit $rc)"; printf '     %s\n' "$out"
}
same() { if [ "$2" = "$3" ]; then echo "ok   $1"; else bad "$1: '$2', not '$3'"; fi; }
code() { curl -s -o /dev/null -w '%{http_code}' "$DOWNLOADS_URL/$1"; }
fulls() { curl -fs "$DOWNLOADS_URL/releases.$1.json" | grep -oE '[0-9.]+-(linux-)?full\.nupkg' | grep -oE '^[0-9.]+' | sort -Vu | paste -sd' '; }

# Any small Windows program will do; vpk brings one.
EXE=$(find "$HOME/.dotnet/tools/.store/vpk" -iname 'stub.exe' | head -1)
# What pack.sh leaves in ./publish, around a stand-in for the game.
release() { # version
  mkdir -p app; head -c 20000 /dev/urandom >app/data
  cp /bin/true app/SpaceAdventure.x86_64; cp "$EXE" app/SpaceAdventure.exe
  vpk pack --packId SpaceAdventure --packVersion "$1" --packDir app --mainExe SpaceAdventure.x86_64 \
    --icon "$HERE/../../client/godot/icon.png" -o Releases >pack.log 2>&1 || { cat pack.log; exit 1; }
  vpk '[win]' pack --packId SpaceAdventure --packVersion "$1" --packDir app --mainExe SpaceAdventure.exe \
    --skipVeloAppCheck --noPortable --icon "$HERE/../../client/icon.ico" -o Releases >pack.log 2>&1 || { cat pack.log; exit 1; }
  rm -rf publish; mkdir publish
  cp Releases/*"-$1-"*.nupkg Releases/SpaceAdventure.AppImage Releases/SpaceAdventure-win-Setup.exe \
    Releases/RELEASES* Releases/releases.*.json Releases/assets.*.json publish/
  rm -rf update-list update-signatures
  python3 "$HERE/update-signature.py" list "$1" && python3 "$HERE/update-signature.py" sign >/dev/null
  cp update-signatures/*.sig publish/
}

expect "check: the token writes and the address serves" pass "serves it" "$HERE/downloads.sh" check
same "check leaves no probe behind" "$(curl -s "$R2_ENDPOINT/sunward-releases?list-type=2" | grep -c '<Key>' || true)" 0
expect "check: a key is missing" reject "R2_SECRET_ACCESS_KEY is not set" env R2_SECRET_ACCESS_KEY= "$HERE/downloads.sh" check
expect "check: the endpoint names the bucket too" reject "no bucket name after it" \
  env R2_ENDPOINT=https://abc.r2.cloudflarestorage.com/sunward-releases "$HERE/downloads.sh" check
expect "check: no such bucket" reject "refused a test file (HTTP 404)" env R2_BUCKET=nope "$HERE/downloads.sh" check
expect "check: the public address is another bucket's" reject "does not serve the bucket" \
  env DOWNLOADS_URL="$R2_ENDPOINT/other" "$HERE/downloads.sh" check

release 1.0.1
mv publish/SpaceAdventure-1.0.1-win.sig kept.sig
expect "publish: without a signature nothing goes up" reject "launchers would refuse" "$HERE/downloads.sh" publish 1.0.1
same "not even the feed" "$(code releases.linux.json)" 404
mv kept.sig publish/SpaceAdventure-1.0.1-win.sig
expect "publish: the first release" pass "1.0.1 is public" "$HERE/downloads.sh" publish 1.0.1
expect "publish: the same release again" pass "1.0.1 is public" "$HERE/downloads.sh" publish 1.0.1
for n in 2 3 4 5 6; do
  release "1.0.$n"
  expect "publish: 1.0.$n" pass "1.0.$n is public" "$HERE/downloads.sh" publish "1.0.$n"
done
same "the feeds keep the newest five, Windows" "$(fulls win)" "1.0.2 1.0.3 1.0.4 1.0.5 1.0.6"
same "the feeds keep the newest five, Linux" "$(fulls linux)" "1.0.2 1.0.3 1.0.4 1.0.5 1.0.6"
same "the sixth oldest is deleted" "$(code SpaceAdventure-1.0.1-full.nupkg) $(code SpaceAdventure-1.0.1-linux-full.nupkg)" "404 404"
same "a kept one is not" "$(code SpaceAdventure-1.0.2-full.nupkg) $(code SpaceAdventure-1.0.2-linux-full.nupkg)" "200 200"
same "the signatures are there, old ones too" "$(code SpaceAdventure-1.0.6-win.sig) $(code SpaceAdventure-1.0.1-linux.sig)" "200 200"
same "the feed is not cached" "$(curl -fsSI "$DOWNLOADS_URL/releases.win.json" | tr -d '\r' | awk 'tolower($1) == "cache-control:" { print $2 }')" no-cache
for c in linux win; do
  expect "the next pack finds the newest, $c" pass "" vpk download http --url "$DOWNLOADS_URL" -o "next-$c" --channel "$c"
done
same "and it is 1.0.6" "$(find next-* -name '*-full.nupkg' -printf '%f\n' | sort | paste -sd' ')" \
  "SpaceAdventure-1.0.6-full.nupkg SpaceAdventure-1.0.6-linux-full.nupkg"
expect "publish: no such bucket fails" reject "" env R2_BUCKET=nope "$HERE/downloads.sh" publish 1.0.6

if [ $fails -ne 0 ]; then echo "downloads: $fails case(s) failed"; exit 1; fi
echo "downloads: all cases pass"
