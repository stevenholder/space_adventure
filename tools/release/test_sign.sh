#!/usr/bin/env bash
# sign.py as Velopack calls it, with a certificate of our own making instead of
# Azure's service. Needs dotnet, java, openssl and Linux.
#
#   tools/release/test_sign.sh     (exit 0 = all cases pass)
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
PATH="$PATH:$HOME/.dotnet/tools"
command -v vpk >/dev/null || dotnet tool install -g vpk --version 1.2.161
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
cd "$T"
export GITHUB_ACTIONS=""
unset AZURE_TENANT_ID AZURE_CLIENT_ID SIGNING_ENDPOINT SIGNING_ACCOUNT SIGNING_PROFILE SIGNING_TOKEN

fails=0
expect() { # name want(pass|reject) pattern command...
  local name=$1 want=$2 pat=$3 out rc=0; shift 3
  out=$("$@" 2>&1) || rc=$?
  if { [ "$want" = pass ] && [ $rc -eq 0 ]; } || { [ "$want" = reject ] && [ $rc -ne 0 ]; }; then
    if grep -q -- "$pat" <<<"$out"; then echo "ok   $name"; return; fi
  fi
  echo "FAIL $name (exit $rc)"; printf '     %s\n' "$out"; fails=$((fails + 1))
}
SIGN=(python3 "$HERE/sign.py")

expect "nothing set up: off" pass "^off$" "${SIGN[@]}" state
expect "half set up: refused, and says what is missing" reject "SIGNING_PROFILE missing" \
  env AZURE_TENANT_ID=a AZURE_CLIENT_ID=b SIGNING_ENDPOINT=c SIGNING_ACCOUNT=d "${SIGN[@]}" state
expect "all set up: on" pass "^on$" \
  env AZURE_TENANT_ID=a AZURE_CLIENT_ID=b SIGNING_ENDPOINT=c SIGNING_ACCOUNT=d SIGNING_PROFILE=e "${SIGN[@]}" state
expect "no identity from GitHub: refused" reject "id-token: write" \
  env -u ACTIONS_ID_TOKEN_REQUEST_URL "${SIGN[@]}" token

STORE=$HOME/.dotnet/tools/.store/vpk
mkdir -p app/game
cp "$(find "$STORE" -iname stub_x64.exe | head -1)" app/SpaceAdventure.exe
cp app/SpaceAdventure.exe app/game/SpaceAdventure.exe
cp "$(find "$STORE" -name 'Velopack*.dll' | head -1)" app/ours.dll
THEIRS=$(find "$STORE" -iname signtool.exe | head -1) # signed by Microsoft
cp "$THEIRS" app/theirs.exe
expect "an unsigned program is found" reject "without a signature" "${SIGN[@]}" check app

openssl req -x509 -newkey rsa:2048 -nodes -keyout k.pem -out c.pem -days 2 -subj "/CN=Test Signer" \
  -addext extendedKeyUsage=codeSigning 2>/dev/null
openssl pkcs12 -export -inkey k.pem -in c.pem -out t.p12 -passout pass:test
export SIGNING_TEST_P12=$T/t.p12
pack() { # version sign-template
  vpk '[win]' pack --packId SpaceAdventure --packVersion "$1" --packTitle "Sunward Divide" --packDir app \
    --mainExe SpaceAdventure.exe --noPortable --skipVeloAppCheck --icon "$HERE/../../client/icon.ico" \
    --signTemplate "$2" --signParallel 500 -o Releases
}
expect "Velopack signs with it" pass "" pack 1.0.1 "python3 $HERE/sign.py sign {{file...}}"
expect "the installer is signed" pass "1 signed" "${SIGN[@]}" check Releases/SpaceAdventure-win-Setup.exe
unzip -q Releases/SpaceAdventure-1.0.1-full.nupkg -d out
expect "everything in the package is signed, the updater too" pass "sign: 6 signed" "${SIGN[@]}" check out
expect "a file with a signature keeps it" pass "" cmp "$THEIRS" out/lib/app/theirs.exe
[ -z "${KEEP:-}" ] || cp -r Releases out c.pem "$KEEP/"

export SIGNING_TEST_P12=$T/none.p12
expect "signing fails: so does the pack" reject "igning command failed" pack 1.0.2 "python3 $HERE/sign.py sign {{file...}}"

if [ $fails -ne 0 ]; then echo "sign: $fails case(s) failed"; exit 1; fi
echo "sign: all cases pass"
