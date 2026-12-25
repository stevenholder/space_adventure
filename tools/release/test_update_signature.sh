#!/usr/bin/env bash
# update-signature.py: what it signs, and what it refuses to. Needs openssl.
#
#   tools/release/test_update_signature.sh     (exit 0 = all cases pass)
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
cd "$T"
export GITHUB_ACTIONS="" UPDATE_KEYS=$T/known.pem
unset UPDATE_SIGNING_KEY
US=(python3 "$HERE/update-signature.py")

fails=0
expect() { # name want(pass|reject) pattern command...
  local name=$1 want=$2 pat=$3 out rc=0; shift 3
  out=$("$@" 2>&1) || rc=$?
  if grep -q "PRIVATE KEY" <<<"$out"; then echo "FAIL $name: printed the key"; fails=$((fails + 1)); return; fi
  if { [ "$want" = pass ] && [ $rc -eq 0 ]; } || { [ "$want" = reject ] && [ $rc -ne 0 ]; }; then
    if grep -q -- "$pat" <<<"$out"; then echo "ok   $name"; return; fi
  fi
  echo "FAIL $name (exit $rc)"; printf '     %s\n' "$out"; fails=$((fails + 1))
}

expect "the launcher's own keys are two that openssl reads" pass "^2$" bash -c \
  "awk '/BEGIN/{n++} {print > (\"k\" n)}' '$HERE/../../client/launcher/update-keys.pem' && for k in k1 k2; do openssl pkey -pubin -in \$k -noout -text; done | grep -c 'prime256v1'"
expect "new keys" pass "safe place" "${US[@]}" new-keys mine
expect "never over old ones" reject "already there" "${US[@]}" new-keys mine
expect "their private halves are the owner's alone" pass "^600 600$" bash -c "stat -c %a mine/*.pem | paste -sd' '"
env UPDATE_KEYS="$T/other.pem" "${US[@]}" new-keys other >/dev/null
MINE=$(cat mine/update-key.pem) SPARE=$(cat mine/update-key-spare.pem) OTHER=$(cat other/update-key.pem)

expect "no launcher keys at all: refused" reject "no public keys" env UPDATE_SIGNING_KEY="$MINE" UPDATE_KEYS="$T/none.pem" "${US[@]}" key
expect "no key: refused" reject "is not set" "${US[@]}" key
expect "something else in its place" reject "not a private key" env UPDATE_SIGNING_KEY=hello "${US[@]}" key
expect "a key no launcher knows" reject "launchers know" env UPDATE_SIGNING_KEY="$OTHER" "${US[@]}" key
expect "the key" pass "one that launchers know" env UPDATE_SIGNING_KEY="$MINE" "${US[@]}" key
expect "the spare key" pass "one that launchers know" env UPDATE_SIGNING_KEY="$SPARE" "${US[@]}" key
expect "the key, pasted on Windows" pass "one that launchers know" env UPDATE_SIGNING_KEY="${MINE//$'\n'/$'\r\n'}" "${US[@]}" key

# A release as pack.sh leaves it, the older one still named in the feed.
asset() { # type version file
  printf '{"PackageId":"SpaceAdventure","Version":"%s","Type":"%s","FileName":"%s","SHA256":"%s","Size":%s}' \
    "$2" "$1" "$3" "$(sha256sum "publish/$3" | cut -d' ' -f1 | tr a-f A-F)" "$(stat -c %s "publish/$3")"
}
mkdir publish
for c in linux- ""; do
  for k in full delta; do echo "$c$k" >"publish/SpaceAdventure-1.0.2-$c$k.nupkg"; done
  echo old >"publish/SpaceAdventure-1.0.1-${c}full.nupkg"
  f=linux; [ -n "$c" ] || f=win
  printf '{"Assets":[%s,%s,%s]}' "$(asset Full 1.0.2 "SpaceAdventure-1.0.2-${c}full.nupkg")" \
    "$(asset Delta 1.0.2 "SpaceAdventure-1.0.2-${c}delta.nupkg")" \
    "$(asset Full 1.0.1 "SpaceAdventure-1.0.1-${c}full.nupkg")" >"publish/releases.$f.json"
done
expect "list" pass "not signed yet" "${US[@]}" list 1.0.2
on_it() { echo "$(wc -l <update-list/SpaceAdventure-1.0.2-win.txt) $(grep -c 1.0.1 update-list/SpaceAdventure-1.0.2-win.txt)"; }
expect "this version's packages are on it, no other's" pass "^3 0$" on_it
expect "a version the feed does not have" reject "one full package" "${US[@]}" list 1.0.3
expect "not signed: check refuses" reject "launchers would refuse" "${US[@]}" check 1.0.2
expect "sign, with a key no launcher knows" reject "launchers know" env UPDATE_SIGNING_KEY="$OTHER" "${US[@]}" sign
expect "sign" pass "signed SpaceAdventure-1.0.2-win" env UPDATE_SIGNING_KEY="$MINE" "${US[@]}" sign
cp update-signatures/*.sig publish/
expect "check" pass "1.0.2 is signed" "${US[@]}" check 1.0.2
cp -r publish kept
again() { rm -rf publish; cp -r kept publish; }

echo changed >publish/SpaceAdventure-1.0.2-delta.nupkg
expect "a package was changed since" reject "is not the file" "${US[@]}" check 1.0.2; again
cp publish/SpaceAdventure-1.0.2-linux.sig publish/SpaceAdventure-1.0.2-win.sig
expect "the other channel's signature" reject "other packages" "${US[@]}" check 1.0.2; again
sed -i 's/ 1.0.2 / 1.0.9 /' publish/SpaceAdventure-1.0.2-win.sig
expect "a signature whose text was edited" reject "not signed with a key" "${US[@]}" check 1.0.2; again
echo "<html>" >publish/SpaceAdventure-1.0.2-win.sig
expect "no signature at all" reject "does not start with a signature" "${US[@]}" check 1.0.2; again
sed -i 's/"FileName":"/&..\/x/' publish/releases.win.json
expect "a file name with a path in it" reject "not one of our packages" "${US[@]}" list 1.0.2; again

if [ $fails -ne 0 ]; then echo "update-signature: $fails case(s) failed"; exit 1; fi
echo "update-signature: all cases pass"
