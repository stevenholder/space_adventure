#!/usr/bin/env python3
"""Sign the Windows build with Azure Artifact Signing (docs/RUNBOOK.md "Signing
the Windows build", #539). The key never leaves Microsoft, and there is no
secret of ours: the workflow's own identity is what Azure trusts.

    tools/release/sign.py state             prints on, or off when nothing is set up
    tools/release/sign.py token             prints an access token, for SIGNING_TOKEN
    tools/release/sign.py sign <file>...    signs those that carry no signature yet
    tools/release/sign.py check <path>...   fails if an .exe or .dll there carries none

pack.sh runs them; Velopack calls `sign` for the files of the package, its own
updater and the installer. A file that is signed already (Microsoft's .NET
files) keeps the signature it has.

Env: AZURE_TENANT_ID, AZURE_CLIENT_ID, SIGNING_ENDPOINT, SIGNING_ACCOUNT,
SIGNING_PROFILE; none is a secret. The test signs with a certificate file
instead: SIGNING_TEST_P12.
"""
import hashlib
import json
import os
import pathlib
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

NAMES = ["AZURE_TENANT_ID", "AZURE_CLIENT_ID", "SIGNING_ENDPOINT", "SIGNING_ACCOUNT", "SIGNING_PROFILE"]
JSIGN = "https://github.com/ebourg/jsign/releases/download/7.7/jsign-7.7.jar"
JSIGN_SHA256 = "61045bff112a523422fc0a8aa90b45c3606666608ad07b180809adc25dea4db1"


def die(what):
    print(f"sign: {what}", file=sys.stderr)
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::error title=signing::{what}", file=sys.stderr)
    sys.exit(1)


def state():
    if os.environ.get("SIGNING_TEST_P12"):
        return "on"
    missing = [n for n in NAMES if not os.environ.get(n)]
    if missing and len(missing) < len(NAMES):
        die(f"only half set up: {', '.join(missing)} missing in the production-release environment")
    return "off" if missing else "on"


def ask(what, url, headers=None, form=None):
    data = urllib.parse.urlencode(form).encode() if form else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers or {}), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        # Azure says here which part of the trust does not match.
        try:
            why = json.loads(e.read()).get("error_description", "").splitlines()[0]
        except (ValueError, IndexError):
            why = ""
        die(f"{what} refused (HTTP {e.code}) {why}")
    except OSError as e:
        die(f"{what} does not answer: {e}")


def token():
    """This run's identity from GitHub, exchanged for a token from Azure."""
    if os.environ.get("SIGNING_TEST_P12"):
        return "test"
    env = os.environ
    if "ACTIONS_ID_TOKEN_REQUEST_URL" not in env:
        die("no identity from GitHub: the job needs id-token: write")
    mine = ask("GitHub's identity token", env["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=api://AzureADTokenExchange",
               {"Authorization": "bearer " + env["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})["value"]
    return ask("Azure's sign-in", f"https://login.microsoftonline.com/{env['AZURE_TENANT_ID']}/oauth2/v2.0/token", form={
        "client_id": env["AZURE_CLIENT_ID"],
        "grant_type": "client_credentials",
        "scope": "https://codesigning.azure.net/.default",
        "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
        "client_assertion": mine,
    })["access_token"]


def signed(path):
    """Whether a Windows program carries a signature; None: it is no such program."""
    with open(path, "rb") as f:
        if f.read(2) != b"MZ":
            return None
        f.seek(0x3C)
        pe, = struct.unpack("<I", f.read(4))
        f.seek(pe)
        if f.read(4) != b"PE\0\0":
            return None
        f.seek(pe + 24)
        wide = f.read(2) == b"\x0b\x02"
        f.seek(pe + 24 + (112 if wide else 96) + 4 * 8)  # the certificate table's entry
        at, size = struct.unpack("<II", f.read(8))
        return at != 0 and size != 0


def jsign():
    jar = pathlib.Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()) / "jsign-7.7.jar"
    if not jar.exists():
        with urllib.request.urlopen(JSIGN, timeout=60) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != JSIGN_SHA256:
            die("the signing tool is not the one we pinned")
        jar.write_bytes(data)
    if hashlib.sha256(jar.read_bytes()).hexdigest() != JSIGN_SHA256:
        die(f"{jar} is not the one we pinned")
    return str(jar)


def sign(files):
    files = [f for f in files if signed(f) is False]
    if not files:
        return
    p12 = os.environ.get("SIGNING_TEST_P12")
    if p12:
        key = ["--storetype", "PKCS12", "--keystore", p12, "--storepass", "test"]
    elif not os.environ.get("SIGNING_TOKEN"):
        die("SIGNING_TOKEN is not set: sign.py token gives it")
    else:
        # It adds Microsoft's timestamp by itself; without one the signature
        # would end with the certificate, after three days.
        key = ["--storetype", "TRUSTEDSIGNING",
               "--keystore", os.environ["SIGNING_ENDPOINT"].removeprefix("https://").rstrip("/"),
               "--storepass", "env:SIGNING_TOKEN",
               "--alias", f"{os.environ['SIGNING_ACCOUNT']}/{os.environ['SIGNING_PROFILE']}"]
    r = subprocess.run(["java", "-jar", jsign(), *key, "--alg", "SHA-256",
                        "--name", "Sunward Divide", "--url", "https://sunwarddivide.com", *files])
    if r.returncode:
        die(f"jsign failed ({r.returncode})")
    check(files)


def check(paths):
    files = []
    for p in map(pathlib.Path, paths):
        files += [f for f in p.rglob("*") if f.suffix.lower() in (".exe", ".dll")] if p.is_dir() else [p]
    found = {str(f): signed(f) for f in files}
    bare = [f for f, s in found.items() if s is False]
    if bare:
        die(f"{len(bare)} without a signature: {', '.join(bare[:10])}")
    n = sum(s is True for s in found.values())
    if n == 0:
        die(f"no Windows program in {', '.join(paths)}")
    print(f"sign: {n} signed")


if __name__ == "__main__":
    what, args = (sys.argv[1:2] or [""])[0], sys.argv[2:]
    if what in ("state", "token") and not args:
        print({"state": state, "token": token}[what]())
    elif what in ("sign", "check") and args:
        {"sign": sign, "check": check}[what](args)
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
