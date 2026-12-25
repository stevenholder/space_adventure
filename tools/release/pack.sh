#!/usr/bin/env bash
# Download the candidate's client exports and pack them with Velopack
# (#152). Shared by the production release job and the rehearsal, so the
# rehearsal packs for real; only the publish step differs.
#
#   tools/release/pack.sh <version> <linux-artifact-id> <windows-artifact-id>
#
# Needs GH_TOKEN (actions: read), GITHUB_REPOSITORY, GITHUB_SERVER_URL, and
# dotnet; to sign the Windows build also java and what sign.py names. Leaves
# this version's files in ./publish, and in ./update-list what the deploy job signs for the launchers.
#
# The artifacts are fetched by ID -- the ones resolve-candidate.sh checked
# belong to the candidate run and sha -- not by name, which a re-run of the
# CI run makes ambiguous.
set -euo pipefail

[ $# -eq 3 ] || { echo "usage: $0 <version> <linux-artifact-id> <windows-artifact-id>" >&2; exit 2; }
V=$1 LINUX_ID=$2 WIN_ID=$3
REPO_URL="$GITHUB_SERVER_URL/$GITHUB_REPOSITORY"

# Before anything slow: Azure's answer, or that nothing is signed (#539).
SIGNER=$(cd "$(dirname "$0")" && pwd)/sign.py
SIGN=()
STATE=$(python3 "$SIGNER" state) # by itself, so that half set up stops here
if [ "$STATE" = on ]; then
  SIGNING_TOKEN=$(python3 "$SIGNER" token)
  export SIGNING_TOKEN
  SIGN=(--signTemplate "python3 $SIGNER sign {{file...}}" --signParallel 500)
else
  echo "::warning::the Windows build is not signed: RUNBOOK \"Signing the Windows build\""
fi

fetch() { # id dir
  gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$1/zip" >"$2.zip"
  rm -rf "$2" && mkdir -p "$2" && unzip -q "$2.zip" -d "$2" && rm "$2.zip"
}
fetch "$LINUX_ID" client-linux
fetch "$WIN_ID" client-windows

# The zip drops the executable bit. The main exe is the launcher (#196) and
# the Godot game sits in game/; an older candidate (a rollback) is the
# single game exe with no game/, and packs the same way.
chmod +x client-linux/SpaceAdventure.x86_64
if [ -f client-linux/game/SpaceAdventure.x86_64 ]; then chmod +x client-linux/game/SpaceAdventure.x86_64; fi
command -v vpk >/dev/null || { dotnet tool install -g vpk --version 1.2.161 && export PATH="$PATH:$HOME/.dotnet/tools"; }
# The previous full package lets pack emit a delta. It comes from where the
# launchers read (downloads.sh), or from the GitHub releases while nothing is
# there yet (#527). Neither is fine: that release is full-only.
for c in linux win; do
  vpk download http --url "${DOWNLOADS_URL:-https://downloads.sunwarddivide.com}" -o Releases --channel "$c" ||
    vpk download github --repoUrl "$REPO_URL" --pre --token "$GH_TOKEN" -o Releases --channel "$c" || true
done
# The title names the shortcuts; on an update Velopack renames the existing
# ones and repoints their icon at the main exe. packId and the exe names are the
# install's identity and never change.
vpk pack --packId SpaceAdventure --packVersion "$V" --packTitle "Sunward Divide" --icon client/godot/icon.png \
  --packDir client-linux --mainExe SpaceAdventure.x86_64 -o Releases
vpk '[win]' pack --packId SpaceAdventure --packVersion "$V" --packTitle "Sunward Divide" --icon client/icon.ico \
  --packDir client-windows --mainExe SpaceAdventure.exe --noPortable "${SIGN[@]}" -o Releases
# Only this version's files go up; older nupkgs were inputs only.
rm -rf publish && mkdir publish
cp Releases/*"-$V-"*.nupkg Releases/SpaceAdventure.AppImage Releases/SpaceAdventure-win-Setup.exe \
  Releases/RELEASES* Releases/releases.*.json Releases/assets.*.json publish/
if [ ${#SIGN[@]} -gt 0 ]; then
  rm -rf signed && unzip -q "publish/SpaceAdventure-$V-full.nupkg" -d signed
  python3 "$SIGNER" check signed publish/SpaceAdventure-win-Setup.exe
  rm -rf signed
fi
python3 "$(dirname "$0")/update-signature.py" list "$V"
ls -la publish
